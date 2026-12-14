// Redaction runs ONCE per turn, before both exporters (plan section 6 tracing contract), using
// yousell's existing classifier (src/lib/safety/data-classifier.ts redactText: email, phone, card,
// SSN, IP). It over-redacts long digit runs such as GTINs in traces, which is the safe direction.
// If redaction itself fails, the text is withheld rather than exported raw.
import { redactText } from '@/lib/safety/data-classifier';

const WORD = String.raw`\p{Lu}[\p{L}'’\-]{0,29}`;
const NAME = `${WORD}(?:[ \\t]+${WORD}){0,2}`;
const STOP = new Set('looking after interested not trying wondering searching buying ordering sure a an the from in at here happy sorry unable still also just'.split(' '));

function redactNames(text: string): string {
  // Quote spans are protected, including curly quotes. Apostrophes inside words are not quotes.
  const quotes = [...text.matchAll(/"[^"]*(?:"|$)|“[^”]*(?:”|$)|(?<!\p{L})'[^']*(?:'|$)|‘[^’]*(?:’|$)/gu)]
    .map((m) => [m.index!, m.index! + m[0].length]);
  const intro = new RegExp(`\\b((?:[Mm]y name is|[Mm]y name['’]s|I am|I['’]m|[Nn]ame:)\\s+)(${NAME})(?=[.!?;,]|\\s*$|[ \\t]+\\p{Ll})`, 'gu');
  const thisIs = new RegExp(`\\b([Tt]his is\\s+)(${NAME})(?=\\s+(?:[Ff]rom|[Aa]t|[Cc]alling|[Ss]peaking|[Hh]ere)\\b|[.!?]|\\s*$)`, 'gu');
  const signoff = new RegExp(`((?:\\b(?:[Rr]egards|[Tt]hanks|[Cc]heers|[Bb]est),\\s*|\\b[Kk]ind regards\\s+|(?:^|\\n)[ \\t]*[Ff]rom[ \\t]+))(${NAME})(?=[.!]?[ \\t\\r\\n]*$)`, 'gu');
  const edits: Array<{ start: number; end: number }> = [];
  for (const re of [intro, thisIs, signoff]) {
    for (const m of text.matchAll(re)) {
      const start = m.index! + m[1].length;
      const end = start + m[2].length;
      if (STOP.has(m[2].split(/\s/)[0].toLowerCase())) continue;
      if (quotes.some(([a, b]) => m.index! < b && end > a)) continue;
      edits.push({ start, end });
    }
  }
  for (const e of edits.sort((a, b) => b.start - a.start)) text = text.slice(0, e.start) + '[NAME]' + text.slice(e.end);
  return text;
}

export function redactForTrace(text: string | undefined | null): string {
  if (!text) return '';
  try {
    const r = redactText(text);
    return r.ok ? redactNames(r.text) : '[REDACTION_FAILED]';
  } catch { return '[REDACTION_FAILED]'; }
}
