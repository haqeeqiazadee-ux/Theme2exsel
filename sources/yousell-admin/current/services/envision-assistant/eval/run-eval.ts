// Eval CLI (card C1 section 5): `npm run eval -- --base-url <service> [--case <id>[,<id>...]] [--out <file>]`.
// --case re-runs only the named cases (E1); the gates are then reported but only over those cases.
// Runs the 50 text and 20 image cases against a LIVE assistant through its own API, signing a fresh
// WP-style assertion per request with ENVISION_ASSERTION_SECRET (read from the environment, never
// printed): text cases -> POST /search (policy cases -> POST /assistant/turn), image cases ->
// POST /assistant/turn with an `image` body. Visual cases read their versioned photo from
// eval/fixtures/images/manifest.json (case id -> product id, file, sha256; Codex C1 R1 #12); a
// missing file or a hash mismatch fails that case honestly.
// Prints the scorecards and the plan 13.3 gate as JSON; exit 0 only when both gates pass.
import { createHash, randomBytes } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { signAssertion } from '../src/http/assertion';
import { runSuites, selectCases, visualFixture, type EvalActual, type ImageCase, type ImageManifest, type TextCase, type Thresholds } from './cases';

const HERE = dirname(fileURLToPath(import.meta.url));
// Bundled to dist/eval-cli.mjs: the datasets sit in ../eval from there.
const EVAL_DIR = existsSync(join(HERE, 'text-cases.json')) ? HERE : resolve(HERE, '..', 'eval');

function arg(name: string): string | undefined {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1] : undefined;
}

function assertionFor(secret: string): string {
  return signAssertion(secret, {
    sid: `eval_${randomBytes(8).toString('hex')}`,
    consent: 'essential',
    trade_customer_id: null,
    exp: Math.floor(Date.now() / 1000) + 60,
    nonce: randomBytes(16).toString('hex'),
  });
}

async function post(base: string, secret: string, path: string, body: unknown): Promise<Record<string, unknown>> {
  const res = await fetch(`${base}${path}`, {
    method: 'POST',
    headers: { 'content-type': 'application/json', 'x-t2x-assertion': assertionFor(secret) },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(60_000),
  });
  const json = (await res.json().catch(() => ({}))) as Record<string, unknown>;
  if (!res.ok) return { __error: `http_${res.status}:${String(json.error ?? '')}` };
  return json;
}

function toActual(body: Record<string, unknown>): EvalActual {
  if (body.__error) return { items: [], error: String(body.__error) };
  const rs = (body.result_set ?? body) as { items?: EvalActual['items'] } | null;
  const route = (body.route as { kind?: string } | null | undefined)?.kind ?? null;
  return { items: rs?.items ?? [], route, citations: (body.citations as string[] | undefined) ?? [] };
}

async function main(): Promise<number> {
  const base = (arg('base-url') ?? '').replace(/\/+$/, '');
  const secret = process.env.ENVISION_ASSERTION_SECRET ?? '';
  if (!/^https?:\/\//.test(base) || !secret) {
    console.error('usage: npm run eval -- --base-url <https://service> [--case id[,id]] [--out file]; ENVISION_ASSERTION_SECRET must be set');
    return 2;
  }
  const fixtureDir = join(EVAL_DIR, 'fixtures', 'images');
  const manifest = JSON.parse(readFileSync(join(fixtureDir, 'manifest.json'), 'utf8')) as ImageManifest;
  const caseFilter = arg('case');
  const allText = JSON.parse(readFileSync(join(EVAL_DIR, 'text-cases.json'), 'utf8')).cases as TextCase[];
  const allImage = JSON.parse(readFileSync(join(EVAL_DIR, 'image-cases.json'), 'utf8')).cases as ImageCase[];
  const known = new Set([...allText, ...allImage].map((c) => c.id));
  let text: TextCase[];
  let image: ImageCase[];
  try {
    text = selectCases(allText, caseFilter, known);
    image = selectCases(allImage, caseFilter, known);
  } catch (err) {
    console.error(err instanceof Error ? err.message : String(err));
    return 2;
  }
  const thresholds = JSON.parse(readFileSync(join(EVAL_DIR, 'thresholds.json'), 'utf8')) as Thresholds;
  const report = await runSuites(text, image, thresholds, {
    text: async (c) =>
      toActual(c.category === 'policy' ? await post(base, secret, '/assistant/turn', { message: c.query }) : await post(base, secret, '/search', { query: c.query, limit: 10 })),
    image: async (c) => {
      let img: Record<string, unknown> = { ...c.image };
      if (c.image.photo_of_product) {
        const f = visualFixture(
          c,
          manifest,
          (file) => (existsSync(join(fixtureDir, file)) ? readFileSync(join(fixtureDir, file)) : null),
          (b) => createHash('sha256').update(b).digest('hex'),
        );
        if (!f.ok) return { items: [], error: f.error };
        const mime = /\.png$/i.test(manifest.cases[c.id].file) ? 'png' : /\.webp$/i.test(manifest.cases[c.id].file) ? 'webp' : 'jpeg';
        img = { image_b64: `data:image/${mime};base64,${f.bytes.toString('base64')}` };
      }
      return toActual(await post(base, secret, '/assistant/turn', { image: img }));
    },
  });
  const out = JSON.stringify(report, null, 1);
  const outFile = arg('out');
  if (outFile) writeFileSync(outFile, out);
  console.log(out);
  return report.passed ? 0 : 1;
}

main().then((code) => process.exit(code));
