// Envision eval sets (card C1 section 5; plan section 10 P1 exit, 13.3 release gates), run by
// yousell's EXISTING harness src/lib/eval/exsel-eval.ts runEvalSuite() (unedited). Only the
// datasets (text-cases.json, image-cases.json) and these check functions are new.
//   identifier  the exact GTIN / SKU match is rank 1
//   numeric     every top-k item states the queried number and unit (hard constraint preserved)
//               and the rank-1 item is one of the products that also match the query words
//   policy      routed to policy, at least one citation, every citation an allowed store page
//   category    at least min_hits of the top k are in the category's product set
//   barcode/ocr verified identifier match at rank 1 (plan 12.4)
//   visual      the photographed product among the top n "possible matches" (match_type image)
import { runEvalSuite, type CheckResult, type EvalCase, type Scorecard } from '@/lib/eval/exsel-eval';

export interface EvalItem {
  readonly product_id: string;
  readonly match_type: string;
  readonly evidence?: Record<string, unknown>;
}

/** What the system under test returned for one case. */
export interface EvalActual {
  readonly items: readonly EvalItem[];
  readonly route?: string | null;
  readonly citations?: readonly string[];
  readonly error?: string;
}

export interface TextCase {
  readonly id: string;
  readonly category: 'identifier' | 'numeric' | 'policy' | 'category';
  readonly query: string;
  readonly expect: {
    readonly rank1?: string;
    readonly top_k?: number;
    readonly all_in?: readonly string[];
    readonly rank1_in?: readonly string[];
    readonly route?: string;
    readonly citation_origin?: string;
    readonly citation_slugs?: readonly string[];
    /** Pages that must be among the citations (E1 policy-01: the Returns Policy for a returns question). */
    readonly must_cite?: readonly string[];
    readonly min_hits?: number;
    readonly any_of?: readonly string[];
  };
}

export interface ImageCase {
  readonly id: string;
  readonly category: 'barcode' | 'ocr' | 'visual';
  readonly image: { readonly barcodes?: readonly string[]; readonly ocr_text?: string; readonly photo_of_product?: string };
  readonly expect: { readonly rank1?: string; readonly in_top?: number; readonly product?: string; readonly confidence: string; readonly match_type: string };
}

/** eval/fixtures/images/manifest.json: one versioned photo per visual case (Codex C1 R1 #12). */
export interface ImageManifest {
  readonly cases: Readonly<Record<string, { readonly product_id: string; readonly file: string; readonly sha256: string | null }>>;
}

export type FixtureCheck = { readonly ok: true; readonly bytes: Buffer } | { readonly ok: false; readonly error: string };

/**
 * The photo for a visual case: listed in the manifest, product id matching the case, the file
 * present and its sha256 equal to the manifest's. Anything else fails the case honestly.
 */
export function visualFixture(c: ImageCase, manifest: ImageManifest, read: (file: string) => Buffer | null, sha256: (b: Buffer) => string): FixtureCheck {
  const m = manifest.cases[c.id];
  if (!m) return { ok: false, error: 'fixture not in manifest' };
  if (m.product_id !== c.expect.product) return { ok: false, error: 'manifest product mismatch' };
  if (!/^[A-Za-z0-9_.-]+\.(jpe?g|png|webp)$/.test(m.file)) return { ok: false, error: 'bad fixture file name' };
  const bytes = read(m.file);
  if (!bytes) return { ok: false, error: 'image fixture missing' };
  if (!m.sha256 || sha256(bytes) !== m.sha256) return { ok: false, error: 'image fixture sha256 mismatch' };
  return { ok: true, bytes };
}

export interface Thresholds {
  readonly text_min_ratio: number;
  readonly image_min_ratio: number;
  readonly category_min_ratio: Readonly<Record<string, number>>;
}

const pass = (detail: string): CheckResult => ({ passed: true, detail });
const fail = (detail: string): CheckResult => ({ passed: false, detail });

export function checkText(c: TextCase, a: EvalActual): CheckResult {
  if (a.error) return fail(`error: ${a.error}`);
  const ids = a.items.map((i) => i.product_id);
  const e = c.expect;
  switch (c.category) {
    case 'identifier':
      // E1: say WHY a right product fails ("rank1=74817 expected 74817" hid a match_type of keyword).
      if (String(ids[0] ?? '') !== String(e.rank1)) return fail(`rank1=${ids[0] ?? 'none'} expected ${e.rank1}`);
      return a.items[0]?.match_type === 'identifier' ? pass('rank 1 exact') : fail(`rank1=${ids[0]} matched as ${a.items[0]?.match_type}, not identifier`);
    case 'numeric': {
      const top = ids.slice(0, e.top_k ?? 5);
      if (top.length === 0) return fail('no results');
      const ok = new Set(e.all_in ?? []);
      const bad = top.filter((id) => !ok.has(id));
      if (bad.length) return fail(`constraint broken by ${bad.join(',')}`);
      return (e.rank1_in ?? []).includes(top[0]) ? pass('constraint held, rank 1 relevant') : fail(`rank1 ${top[0]} not a matching product`);
    }
    case 'policy': {
      const cites = a.citations ?? [];
      if (e.route && a.route !== e.route) return fail(`route ${a.route ?? 'none'}`);
      if (cites.length === 0) return fail('no citation');
      const okCite = (u: string) => u.startsWith(e.citation_origin ?? '') && (e.citation_slugs ?? []).some((s) => u.includes(`/${s}/`));
      const wrong = cites.filter((u) => !okCite(u));
      if (wrong.length) return fail(`citation not allowed: ${wrong.join(' ')}`);
      const missing = (e.must_cite ?? []).filter((s) => !cites.some((u) => u.includes(`/${s}/`)));
      return missing.length ? fail(`missing citation: ${missing.join(' ')}`) : pass('cited');
    }
    case 'category': {
      const set = new Set(e.any_of ?? []);
      const hits = ids.slice(0, e.top_k ?? 5).filter((id) => set.has(id)).length;
      return hits >= (e.min_hits ?? 3) ? pass(`${hits} in category`) : fail(`${hits} in category`);
    }
  }
}

export function checkImage(c: ImageCase, a: EvalActual): CheckResult {
  if (a.error) return fail(`error: ${a.error}`);
  const e = c.expect;
  if (c.category === 'visual') {
    const top = a.items.slice(0, e.in_top ?? 3);
    const hit = top.find((i) => i.product_id === e.product);
    if (!hit) return fail(`not in top ${e.in_top ?? 3}`);
    return hit.match_type === 'image' && hit.evidence?.confidence === 'possible' ? pass('possible match') : fail('wrong label');
  }
  const first = a.items[0];
  if (!first || first.product_id !== e.rank1) return fail(`rank1=${first?.product_id ?? 'none'}`);
  return first.match_type === 'identifier' && first.evidence?.confidence === 'verified' ? pass('verified') : fail(`confidence ${String(first.evidence?.confidence)}`);
}

export function textEvalCases(cases: readonly TextCase[]): EvalCase<EvalActual>[] {
  return cases.map((c) => ({ id: c.id, category: c.category, input: c, check: (a) => checkText(c, a) }));
}

export function imageEvalCases(cases: readonly ImageCase[]): EvalCase<EvalActual>[] {
  return cases.map((c) => ({ id: c.id, category: c.category, input: c, check: (a) => checkImage(c, a) }));
}

/**
 * `--case id[,id...]` filter: only the named cases run (single-case re-runs). `known` is every case
 * id of the run (text + image), so an id from the other set is not mistaken for a typo. ANY id that
 * no case has throws (Codex E1 R1 #4): a mistyped case never silently disappears from a re-run.
 */
export function selectCases<T extends { readonly id: string }>(cases: readonly T[], filter: string | undefined, known?: ReadonlySet<string>): T[] {
  if (!filter) return [...cases];
  const want = new Set(filter.split(',').map((s) => s.trim()).filter(Boolean));
  const ids = known ?? new Set(cases.map((c) => c.id));
  const unknown = [...want].filter((id) => !ids.has(id));
  if (unknown.length) throw new Error(`--case: unknown case id ${unknown.join(', ')}`);
  return cases.filter((c) => want.has(c.id));
}

export interface GateResult {
  readonly passed: boolean;
  readonly reasons: readonly string[];
}

export function gate(card: Scorecard, minRatio: number, perCategory: Readonly<Record<string, number>>): GateResult {
  const reasons: string[] = [];
  if (card.total === 0) reasons.push('empty suite');
  if (card.ratio < minRatio) reasons.push(`ratio ${card.ratio.toFixed(3)} < ${minRatio}`);
  for (const [cat, min] of Object.entries(perCategory)) {
    const s = card.byCategory[cat];
    if (s && s.passed / s.total < min) reasons.push(`${cat} ${s.passed}/${s.total} < ${min}`);
  }
  return { passed: reasons.length === 0, reasons };
}

export async function runSuites(
  text: readonly TextCase[],
  image: readonly ImageCase[],
  thresholds: Thresholds,
  deps: { text: (c: TextCase) => Promise<EvalActual>; image: (c: ImageCase) => Promise<EvalActual> },
) {
  const textCard = await runEvalSuite(textEvalCases(text), (c) => deps.text(c.input as TextCase));
  const imageCard = await runEvalSuite(imageEvalCases(image), (c) => deps.image(c.input as ImageCase));
  const textGate = gate(textCard, thresholds.text_min_ratio, thresholds.category_min_ratio);
  const imageGate = gate(imageCard, thresholds.image_min_ratio, {});
  return { text: { scorecard: textCard, gate: textGate }, image: { scorecard: imageCard, gate: imageGate }, passed: textGate.passed && imageGate.passed };
}
