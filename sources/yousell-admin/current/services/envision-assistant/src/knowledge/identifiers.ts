// Query identifier and number extraction for the hard-constraint rules (plan section 3).
//
// toGtin14 is a PORT of Amazon-B2B scripts/t2x_envision/identity_stamp/match.py idstamp_gtin14()
// (GS1 check digit, GTIN-8/12/13/14 padded to 14, all-zero rejected). It is the canonical key the
// store carries as `envision_gtin14`. No TypeScript GTIN validator exists in yousell (searched
// src/lib for gtin/check digit helpers), so the Python rule is ported line for line.

export function toGtin14(token: unknown): string | null {
  const d = String(token ?? '').replace(/[\s-]/g, '');
  if (!/^\d+$/.test(d) || ![8, 12, 13, 14].includes(d.length) || /^0+$/.test(d)) return null;
  const g = d.padStart(14, '0');
  let total = 0;
  for (let i = 0; i < 13; i++) total += Number(g[i]) * (i % 2 === 0 ? 3 : 1);
  return (10 - (total % 10)) % 10 === Number(g[13]) ? g : null;
}

/** Same normalisation the AB2B matcher uses for SKU / MPN comparison (alnum, lower case). */
export function alnum(v: unknown): string {
  return String(v ?? '').toLowerCase().replace(/[^a-z0-9]/g, '');
}

export interface QueryNumber {
  readonly value: number;
  readonly unit: string;
  readonly raw: string;
}

const UNIT_ALIASES: Readonly<Record<string, string>> = {
  tb: 'tb', terabyte: 'tb', terabytes: 'tb',
  gb: 'gb', gigabyte: 'gb', gigabytes: 'gb',
  mb: 'mb',
  w: 'w', watt: 'w', watts: 'w',
  v: 'v', volt: 'v', volts: 'v',
  mah: 'mah',
  hz: 'hz', mhz: 'mhz', ghz: 'ghz',
  port: 'port', ports: 'port',
  inch: 'in', inches: 'in', in: 'in', '"': 'in',
  mm: 'mm', cm: 'cm', m: 'm',
  kg: 'kg', g: 'g',
  gbps: 'gbps', mbps: 'mbps',
  k: 'k', p: 'p',
};

// E1 (live eval num-06): "48-port" (number, hyphen, unit) is a constraint too; it was missed and
// 8-port switches were returned for a 48-port query.
const NUMBER_UNIT = /(?<![\w.])(\d+(?:[.,]\d+)?)(?:\s*|-)(terabytes?|tb|gigabytes?|gb|mb|watts?|w|volts?|v|mah|ghz|mhz|hz|ports?|inch(?:es)?|in|"|mm|cm|kg|gbps|mbps|k|p|g|m)(?![a-z])/gi;

/** Numbers with a unit ("8TB", "24 ports", "27 inch"). Bare numbers are not constraints. */
export function extractNumbers(text: string): QueryNumber[] {
  const out: QueryNumber[] = [];
  for (const m of text.matchAll(NUMBER_UNIT)) {
    const unit = UNIT_ALIASES[m[2].toLowerCase()];
    if (!unit) continue;
    out.push({ value: Number(m[1].replace(',', '.')), unit, raw: m[0] });
  }
  return out;
}

/** True when `text` states exactly this number with this unit (8TB never matches 18TB or 8.5TB). */
export function mentionsNumber(text: string, n: QueryNumber): boolean {
  for (const m of extractNumbers(text)) {
    if (m.unit === n.unit && m.value === n.value) return true;
  }
  return false;
}

export interface QueryIdentifiers {
  readonly gtins: readonly string[];
  /** Normalised alnum tokens that look like part numbers (letters and >= 2 digits, length >= 4). */
  readonly codes: readonly string[];
}

export function extractIdentifiers(query: string): QueryIdentifiers {
  const gtins = new Set<string>();
  const codes = new Set<string>();
  for (const raw of query.split(/[\s,;|]+/)) {
    const g = toGtin14(raw);
    if (g) {
      gtins.add(g);
      continue;
    }
    const a = alnum(raw);
    // Part-number shape: >= 4 chars, letters AND at least two digits ("2-bay", "i7" are not codes;
    // "057H", "WD80EFAX", "DS224+" are), and not a number with a unit ("8TB").
    const digits = (a.match(/\d/g) ?? []).length;
    if (a.length >= 4 && /[a-z]/.test(a) && digits >= 2 && extractNumbers(raw).length === 0) codes.add(a);
  }
  // E1 (live eval id-sku-01): a part number with a space or slash in it ("S1203 TASTATUR/CH") is one
  // identifier. The whole short query, as alnum, is also a code candidate; it only ever matches a
  // product whose SKU / MPN normalises to exactly the same string.
  const tokens = query.split(/[\s,;|]+/).filter(Boolean);
  const whole = alnum(query);
  if (tokens.length >= 2 && tokens.length <= 3 && whole.length >= 6 && whole.length <= 40 && /[a-z]/.test(whole) && (whole.match(/\d/g) ?? []).length >= 2 && gtins.size === 0) {
    codes.add(whole);
  }
  return { gtins: [...gtins], codes: [...codes] };
}
