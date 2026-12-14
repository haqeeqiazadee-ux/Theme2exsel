// Bundles the envision-assistant service. yousell-admin src/lib modules are read IN PLACE
// from this same repository (services/envision-assistant/../../src/lib): no copies, no edits.
// npm packages stay external and resolve from this folder's node_modules at runtime.
//
// Host bindings (spike opt1 pattern, following digital-marketing-agency host-bindings.ts):
//  - the Next.js `@/` alias resolves to <repo>/src;
//  - `server-only` resolves to an empty module (a standalone Node service is server-only);
//  - `@/lib/supabase` resolves to src/shims/supabase.ts, which delegates to the INJECTED cost store;
//  - retired Groq model ids in routing/decide.ts are remapped from config/model-remap.json.
import { build } from 'esbuild';
import { existsSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = resolve(process.env.YOUSELL_ROOT ?? join(HERE, '..', '..'));
const REMAP = JSON.parse(readFileSync(join(HERE, 'config', 'model-remap.json'), 'utf8'));

const SHIMS = {
  'server-only': join(HERE, 'src/shims/server-only.ts'),
  '@/lib/supabase': join(HERE, 'src/shims/supabase.ts'),
};

const remapReport = { file: REMAP.file, retired: REMAP.retired, replaced: [] };

/** Applies config/model-remap.json to decide.ts text; throws if the source drifted. */
export function applyModelRemap(src, remap = REMAP) {
  const literal = `'${remap.retired}'`;
  const total = src.split(literal).length - 1;
  if (total !== remap.expectedOccurrences) {
    throw new Error(`model remap drift: ${remap.file} has ${total} x ${literal}, config expects ${remap.expectedOccurrences}`);
  }
  let out = src;
  const replaced = [];
  for (const rule of remap.anchored) {
    const re = new RegExp(rule.pattern, 'g');
    const matches = out.match(re) ?? [];
    if (matches.length !== rule.expectedMatches) {
      throw new Error(`model remap drift: anchor /${rule.pattern}/ matched ${matches.length}, expected ${rule.expectedMatches}`);
    }
    out = out.replace(re, (m) => m.replace(literal, JSON.stringify(rule.model).replace(/"/g, "'")));
    replaced.push({ anchor: rule.pattern, model: rule.model, count: matches.length });
  }
  const rest = out.split(literal).length - 1;
  out = out.split(literal).join(`'${remap.default}'`);
  replaced.push({ anchor: 'default', model: remap.default, count: rest });
  return { out, replaced };
}

export const yousellHostBindings = {
  name: 'yousell-host-bindings',
  setup(b) {
    b.onResolve({ filter: /^(server-only|@\/.*)$/ }, (args) => {
      if (SHIMS[args.path]) return { path: SHIMS[args.path] };
      const base = join(REPO_ROOT, 'src', args.path.slice(2));
      for (const cand of [`${base}.ts`, `${base}.tsx`, join(base, 'index.ts')]) {
        if (existsSync(cand)) return { path: cand };
      }
      return { errors: [{ text: `yousell module not found: ${args.path}` }] };
    });
    b.onLoad({ filter: /routing[\\/]decide\.ts$/ }, (args) => {
      const { out, replaced } = applyModelRemap(readFileSync(args.path, 'utf8'));
      remapReport.replaced = replaced;
      return { contents: out, loader: 'ts' };
    });
  },
};

async function main() {
  const t0 = Date.now();
  const common = {
    bundle: true,
    platform: 'node',
    format: 'esm',
    target: 'node22',
    packages: 'external',
    logLevel: 'warning',
    sourcemap: false,
    tsconfigRaw: { compilerOptions: { target: 'es2022' } },
  };
  // bootstrap.mjs applies host env BEFORE app.mjs evaluates yousell provider.ts (it reads env at load).
  await build({ ...common, entryPoints: [join(HERE, 'src/bootstrap.ts')], outfile: join(HERE, 'dist/bootstrap.mjs'), external: ['./app.mjs'] });
  const r = await build({
    ...common,
    entryPoints: [join(HERE, 'src/app.ts')],
    outfile: join(HERE, 'dist/app.mjs'),
    plugins: [yousellHostBindings],
    metafile: true,
  });
  const yousellInputs = Object.keys(r.metafile.inputs)
    .map((p) => p.replace(/\\/g, '/'))
    .filter((p) => /(^|\/)src\/lib\//.test(p) && !p.startsWith('src/'))
    .sort();
  // Nightly ingest CLI (card C1 section 6): plain fetch, no yousell modules.
  await build({ ...common, entryPoints: [join(HERE, 'src/ingest-cli.ts')], outfile: join(HERE, 'dist/ingest-cli.mjs') });
  // Eval CLI (card C1 section 5): runs yousell exsel-eval.ts runEvalSuite in place. Not in the image
  // (eval/ is outside the Docker context), so it is built only where eval/ exists.
  if (existsSync(join(HERE, 'eval/run-eval.ts'))) {
    await build({ ...common, entryPoints: [join(HERE, 'eval/run-eval.ts')], outfile: join(HERE, 'dist/eval-cli.mjs'), plugins: [yousellHostBindings] });
  }
  writeFileSync(join(HERE, 'dist/meta.json'), JSON.stringify(r.metafile));
  writeFileSync(join(HERE, 'dist/build-info.json'), JSON.stringify({ modelRemap: remapReport, yousellInputs }, null, 2));
  console.log(`build ok in ${Date.now() - t0} ms; app.mjs ${statSync(join(HERE, 'dist/app.mjs')).size} bytes; yousell inputs ${yousellInputs.length}`);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  await main();
}
