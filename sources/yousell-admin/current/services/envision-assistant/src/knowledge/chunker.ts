// Policy page chunker: a PORT of yousell scripts/oneshot/build_public_knowledge.py _chunk_content
// (char window, paragraph boundaries kept, overlap carried from the flushed buffer), per reuse
// map item 3. Defaults are sized to ~400 tokens per chunk (plan 12.9): 1600 chars, 200 overlap.
// Each chunk carries its page url and section heading; ids hash the page url, the text and its
// occurrence number on the page, so unchanged text keeps its id across nightly runs (even when other
// text is inserted before it) and no two chunks share one.
//
// E1 (live eval 2026-11-14: answers quoted chunks starting mid-word, "ited Kingdom ..."):
//  - the overlap is carried as whole sentences only (the Python pattern's raw last-N-chars carry
//    cut words in half); with no sentence that fits, there is no overlap;
//  - a paragraph longer than the window is split at sentence boundaries, and a sentence longer than
//    the window at word boundaries: no chunk ever starts or ends mid-word;
//  - policy pages are first split into SECTIONS at their numbered headings ("1. Scope ...", "6.3")
//    or markdown headings; chunks never cross a top-level section, and each chunk's heading is its
//    section's;
//  - single line breaks inside a paragraph (copied page text) are joined with a space.
import { createHash } from 'node:crypto';

const SENTENCE_END = /(?<=[.!?;:])\s+(?=[("'“‘A-Z0-9])/;

/** Sentences of a paragraph (a fragment without an end mark is one sentence). */
export function sentences(text: string): string[] {
  return text.split(SENTENCE_END).map((s) => s.trim()).filter(Boolean);
}

/** Splits text longer than max at sentence, then word boundaries. Never mid-word. */
export function splitLong(text: string, max: number): string[] {
  if (text.length <= max) return [text];
  const out: string[] = [];
  let cur = '';
  const push = () => {
    if (cur) out.push(cur);
    cur = '';
  };
  for (const s of sentences(text)) {
    if (s.length > max) {
      push();
      let line = '';
      for (const w of s.split(/\s+/)) {
        if (line && line.length + 1 + w.length > max) {
          out.push(line);
          line = '';
        }
        line = line ? `${line} ${w}` : w;
      }
      if (line) cur = line;
      continue;
    }
    if (cur && cur.length + 1 + s.length > max) push();
    cur = cur ? `${cur} ${s}` : s;
  }
  push();
  return out;
}

/** The trailing whole sentences of `chunk` that fit in `max` chars ('' when none does). */
export function sentenceOverlap(chunk: string, max: number): string {
  const ss = sentences(chunk.replace(/\n\n/g, ' '));
  let carry = '';
  for (let i = ss.length - 1; i >= 0; i--) {
    const next = carry ? `${ss[i]} ${carry}` : ss[i];
    if (next.length > max) break;
    carry = next;
  }
  // Never carry the whole chunk (that would duplicate it).
  return carry && carry.length < chunk.length ? carry : '';
}

export function chunkContent(text: string, targetChars = 1600, overlapChars = 200): string[] {
  const paragraphs = text
    .split(/\n\s*\n/)
    .map((p) => p.replace(/\s*\n\s*/g, ' ').replace(/[ \t]+/g, ' ').trim())
    .filter(Boolean)
    .flatMap((p) => splitLong(p, targetChars));
  if (paragraphs.join('\n\n').length <= targetChars) return paragraphs.length ? [paragraphs.join('\n\n')] : [];
  const chunks: string[] = [];
  let buf: string[] = [];
  let bufLen = 0;
  for (const para of paragraphs) {
    const paraLen = para.length + 2;
    if (bufLen + paraLen > targetChars && buf.length) {
      chunks.push(buf.join('\n\n').trim());
      const carry = sentenceOverlap(chunks[chunks.length - 1], overlapChars);
      buf = carry && carry.length + paraLen <= targetChars ? [carry] : [];
      bufLen = buf.length ? carry.length : 0;
    }
    buf.push(para);
    bufLen += paraLen;
  }
  if (buf.length) {
    const tail = buf.join('\n\n').trim();
    if (tail) chunks.push(tail);
  }
  return chunks;
}

export interface PolicyChunk {
  readonly id: string;
  readonly url: string;
  readonly heading: string;
  readonly text: string;
  readonly index: number;
  readonly updatedAt: string;
}

/** A top-level section heading: "1. Scope and Applicability", "## Returns". Not a clause ("1.1 ..."). */
const SECTION_HEADING = /^(?:#{1,4}\s+(.{1,120})|(\d{1,2})\.\s+([A-Z][^.\n]{1,100}))$/;

export interface PolicySection {
  readonly heading: string;
  readonly text: string;
}

/**
 * Splits a page at its top-level headings, LINE by line (Codex E1 R1 #2): a heading line starts a
 * new section whether or not a blank line precedes it ("1. Scope\nScope text.\n2. Returns\n...").
 * Text before the first heading is under the page title.
 */
export function policySections(text: string, title: string): PolicySection[] {
  const sections: Array<{ heading: string; lines: string[] }> = [{ heading: title, lines: [] }];
  for (const raw of text.split('\n')) {
    const m = SECTION_HEADING.exec(raw.trim());
    if (m) sections.push({ heading: (m[1] ?? `${m[2]}. ${m[3]}`).trim(), lines: [raw.trim(), ''] });
    else sections[sections.length - 1].lines.push(raw);
  }
  return sections
    .map((s) => ({ heading: s.heading, text: s.lines.join('\n').trim() }))
    .filter((s) => s.text);
}

/**
 * Chunk id (Codex E1 R1 #3): page url + chunk TEXT + the occurrence number of that exact text on
 * the page (0 for the first, 1 for a repeat, ...). Content-based, so an unchanged section keeps its
 * id when text is inserted before it; the occurrence number still keeps repeated boilerplate apart.
 */
export function chunkId(url: string, text: string, occurrence: number): string {
  return createHash('sha256').update(`${url}\n${occurrence}\n${text}`).digest('hex').slice(0, 32);
}

export function chunkPolicyPage(page: { url: string; title: string; text: string; updatedAt: string }): PolicyChunk[] {
  const out: PolicyChunk[] = [];
  const seen = new Map<string, number>();
  for (const section of policySections(page.text, page.title)) {
    for (const text of chunkContent(section.text)) {
      const occurrence = seen.get(text) ?? 0;
      seen.set(text, occurrence + 1);
      out.push({ id: chunkId(page.url, text, occurrence), url: page.url, heading: section.heading, text, index: out.length, updatedAt: page.updatedAt });
    }
  }
  return out;
}

/** Prefix that turns a page-title word into its own sparse term ("return" -> "titlereturn"). */
const TITLE_FIELD = 'title';
const titleTerms = (title: string) =>
  policyTerms(title)
    .split(' ')
    .filter(Boolean)
    .map((w) => `${TITLE_FIELD}${w}`)
    .join(' ');

/**
 * The text a policy chunk's sparse (BM25) vector is computed from (E1 policy-01): the section heading
 * and the chunk in the policy vocabulary, plus the PAGE TITLE as a separate field (each title word
 * also as "title<word>"). A returns question then matches "titlereturn titlepolicy" on the Returns
 * Policy page only, so that page outranks a returns clause inside the Terms. The stored and quoted
 * chunk text is unchanged.
 */
export function policySparseText(title: string, heading: string, text: string): string {
  // Title in the body (twice) and as its own field (twice): both raise the page's own chunks.
  return `${policyTerms(`${title} ${title} ${heading} ${text}`)} ${titleTerms(title)} ${titleTerms(title)}`;
}

/** The query side of the same vocabulary: its terms, and each term again as a title-field term. */
export function policyQueryText(query: string): string {
  return `${policyTerms(query)} ${titleTerms(query)}`;
}

/** Function words that carry no policy meaning (E1: "what", "your", "about" outscored "returns"). */
const STOPWORDS = new Set(
  ('a an the and or but of to in on for with at by from into onto over under is are was were be been being do does did done ' +
    'what which who whom whose how why when where your yours you our ours we us my me mine i it its this that these those ' +
    'can could should would will shall may might must have has had having not no nor about as if than then so such there ' +
    'their theirs they them he she his her hers any all some please say says said tell me also just very').split(' '),
);

/**
 * The policy sparse vocabulary (documents AND queries go through it, so they always agree):
 * lower case, function words dropped, a plain plural folded to its singular ("returns" -> "return",
 * "policies" -> "policy"). Policy-only: product vectors keep yousell bm25Sparse's own tokens.
 */
export function policyTerms(text: string): string {
  return (text.toLowerCase().match(/[a-z0-9]+/g) ?? [])
    .filter((w) => !STOPWORDS.has(w))
    .map((w) => (w.length > 4 && w.endsWith('ies') ? `${w.slice(0, -3)}y` : w.length > 3 && w.endsWith('s') && !w.endsWith('ss') ? w.slice(0, -1) : w))
    .join(' ');
}
