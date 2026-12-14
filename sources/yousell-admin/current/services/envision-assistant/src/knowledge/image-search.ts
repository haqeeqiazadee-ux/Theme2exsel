// The graph's image route (plan 12.4 image identification confidence; card C1 section 4).
// Methods in order of certainty, the first two before any visual similarity:
//  1. Barcode: each code through toGtin14 (the port of AB2B idstamp_gtin14: GS1 check digit, padded
//     to GTIN-14); an exact envision_gtin14 match from the search pipeline is VERIFIED.
//  2. OCR'd part number / MPN / GTIN (OCR text arrives as tool input from the widget): the text is
//     untrusted, so it first passes yousell's evaluatePromptInjection() (a BLOCK/REJECT drops it) and
//     only identifier tokens (extractIdentifiers) are used from it; the text itself never reaches a
//     model or a reply. One exact hit = VERIFIED, several = AMBIGUOUS.
//  3. Visual similarity (voyage-multimodal-3 query embedding against envision_product_images): only
//     ever POSSIBLE matches (match_type 'image'), never a proof of model or compatibility.
// Two verified methods that disagree -> CONFLICT: both shown, the visitor confirms.
import { evaluatePromptInjection } from '@/lib/security/prompt-injection-guardrail';
import { fundedCall, type RetrievalFunding } from './funding';
import { extractIdentifiers, toGtin14 } from './identifiers';
import type { ImageEmbedder } from './multimodal-embedder';
import { QUERY_BACKOFF } from './voyage-pacing';
import { searchDense, type CollectionSpec, type QdrantContext } from './qdrant';
import { buildResultSet, type ResultItem, type ResultSet, type SearchFilters } from './result-contract';

/** Worst-case USD for one query image (16 MP cap = ~28.6k tokens at $0.12/M; a thumbnail is ~120 tokens). */
export const IMAGE_QUERY_WORST_USD = 0.004;
const MAX_CODES = 5;

export interface ImageQuery {
  readonly barcodes?: readonly string[];
  readonly ocr_text?: string;
  readonly image_b64?: string;
}

export type ImageConfidence = 'verified' | 'ambiguous' | 'conflict' | 'possible' | 'none';

export interface ImageSearchDeps {
  readonly search: (query: string, filters: SearchFilters) => Promise<{ resultSet: ResultSet; degraded: readonly string[]; texts?: ReadonlyMap<string, string> }>;
  readonly imageIndex?: {
    readonly qdrant: QdrantContext;
    readonly spec: CollectionSpec;
    readonly embedder: ImageEmbedder;
    readonly funding?: RetrievalFunding;
  };
}

export interface ImageSearchResult {
  readonly resultSet: ResultSet;
  readonly confidence: ImageConfidence;
  readonly degraded: readonly string[];
  readonly texts: ReadonlyMap<string, string>;
}

type Hit = { id: string; method: 'barcode' | 'ocr' };

async function identifierHits(deps: ImageSearchDeps, code: string, kind: 'gtin14' | 'any', texts: Map<string, string>, degraded: string[]): Promise<string[]> {
  const r = await deps.search(code, {});
  degraded.push(...r.degraded);
  for (const [k, v] of r.texts ?? []) texts.set(k, v);
  return r.resultSet.items
    .filter((i) => i.match_type === 'identifier' && (kind === 'any' || i.evidence.matched_identifier === 'gtin14'))
    .map((i) => i.product_id);
}

export async function runImageSearch(deps: ImageSearchDeps, q: ImageQuery): Promise<ImageSearchResult> {
  const degraded: string[] = [];
  const texts = new Map<string, string>();

  // 1. barcode
  const gtins = [...new Set((q.barcodes ?? []).map((b) => toGtin14(b)).filter((g): g is string => g !== null))].slice(0, MAX_CODES);
  const barcode = new Set<string>();
  for (const g of gtins) for (const id of await identifierHits(deps, g, 'gtin14', texts, degraded)) barcode.add(id);

  // 2. OCR (untrusted text: guardrail first, identifiers only)
  const ocr = new Set<string>();
  if (q.ocr_text) {
    const d = evaluatePromptInjection(q.ocr_text, { surface: 'product_description_input', maxInputLength: 2000 });
    if (!d.allowed) degraded.push('ocr_rejected');
    else {
      const ids = extractIdentifiers(d.sanitizedInput);
      const codes = [...ids.gtins, ...ids.codes].slice(0, MAX_CODES);
      for (const c of codes) for (const id of await identifierHits(deps, c, 'any', texts, degraded)) ocr.add(id);
    }
  }

  const items: Array<Omit<ResultItem, 'rank'>> = [];
  const push = (hits: Hit[], confidence: 'verified' | 'ambiguous' | 'conflict') => {
    for (const h of hits) {
      if (items.some((i) => i.product_id === h.id)) continue;
      items.push({ product_id: h.id, match_type: 'identifier', evidence: { method: h.method, confidence } });
    }
  };
  const B: Hit[] = [...barcode].map((id) => ({ id, method: 'barcode' as const }));
  const O: Hit[] = [...ocr].map((id) => ({ id, method: 'ocr' as const }));
  let confidence: ImageConfidence = 'none';
  const ocrVerified = O.length === 1;
  if (B.length && ocrVerified && !barcode.has(O[0].id)) {
    confidence = 'conflict';
    push([...B, ...O], 'conflict');
  } else if (B.length) {
    confidence = B.length === 1 ? 'verified' : 'ambiguous';
    push(B, confidence);
  } else if (ocrVerified) {
    confidence = 'verified';
    push(O, 'verified');
  } else if (O.length > 1) {
    confidence = 'ambiguous';
    push(O, 'ambiguous');
  }

  // 3. visual similarity, only when no identifier method found anything
  if (confidence === 'none' && q.image_b64) {
    const ix = deps.imageIndex;
    if (!ix) degraded.push('image_index_unconfigured');
    else {
      try {
        // Reserved for every attempt the query embedder may make (Codex C1 R1 #5).
        const v = await fundedCall(ix.funding, IMAGE_QUERY_WORST_USD * QUERY_BACKOFF.maxAttempts, () => ix.embedder.embedImages([{ kind: 'base64', dataUrl: q.image_b64! }]));
        if (!v.funded) degraded.push('image_unfunded');
        else {
          const hits = await searchDense(ix.qdrant, ix.spec, v.value[0], {}, 30);
          const best = new Map<string, { score: number; title?: string }>();
          for (const h of hits) {
            const pid = h.payload.product_id;
            const prev = best.get(pid);
            if (!prev || h.score > prev.score) best.set(pid, { score: h.score, title: typeof h.payload.summary === 'string' ? h.payload.summary : undefined });
          }
          for (const [pid, b] of [...best.entries()].sort((a, z) => z[1].score - a[1].score).slice(0, 5)) {
            items.push({ product_id: pid, match_type: 'image', evidence: { method: 'visual', confidence: 'possible', label: 'possible matches', score: Number(b.score.toFixed(6)) } });
            if (b.title && !texts.has(pid)) texts.set(pid, b.title);
          }
          if (items.length) confidence = 'possible';
        }
      } catch {
        degraded.push('image_search');
      }
    }
  }

  const label = [gtins.length ? 'barcode' : '', q.ocr_text ? 'ocr' : '', q.image_b64 ? 'photo' : ''].filter(Boolean).join('+') || 'none';
  return { resultSet: buildResultSet(`[image:${label}] ${gtins.join(' ')}`.trim(), {}, items), confidence, degraded, texts };
}

const firstLine = (t: string | undefined) => (t ?? '').split('\n')[0].trim().slice(0, 160);

/** Deterministic reply for each confidence level (plan 12.4 labels). */
export function imageReply(r: ImageSearchResult): string {
  const names = r.resultSet.items.slice(0, 5).map((i) => `- ${firstLine(r.texts.get(i.product_id)) || `Product ${i.product_id}`}`);
  switch (r.confidence) {
    case 'verified':
      return `Verified match from the ${r.resultSet.items[0].evidence.method === 'barcode' ? 'barcode' : 'printed part number'}:\n${names[0]}`;
    case 'ambiguous':
      return `The code in your photo matches more than one product. Please pick the one you have:\n${names.join('\n')}`;
    case 'conflict':
      return `The barcode and the printed part number point to different products. Please confirm which one you have:\n${names.join('\n')}`;
    case 'possible':
      return `Possible matches (visual similarity only; this does not confirm the exact model or compatibility):\n${names.join('\n')}`;
    default:
      return 'I could not identify the product from the photo. Please type the part number or the barcode number.';
  }
}
