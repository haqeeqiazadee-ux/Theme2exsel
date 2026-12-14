// Service-local vitest config. Resolves yousell modules from this same repo exactly like build.mjs
// (same host bindings, same model remap), so tests exercise the code the bundle ships.
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';
// @ts-expect-error -- plain ESM build script
import { applyModelRemap } from './build.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, '..', '..');

export default defineConfig({
  test: {
    environment: 'node',
    include: ['test/**/*.test.ts'],
    testTimeout: 20_000,
    pool: 'forks',
  },
  resolve: {
    alias: [
      { find: /^server-only$/, replacement: resolve(HERE, 'src/shims/server-only.ts') },
      { find: /^@\/lib\/supabase$/, replacement: resolve(HERE, 'src/shims/supabase.ts') },
      { find: /^@\//, replacement: `${resolve(REPO, 'src')}/` },
    ],
  },
  plugins: [
    {
      name: 'model-remap',
      enforce: 'pre',
      load(id: string) {
        if (!/routing[\\/]decide\.ts$/.test(id)) return null;
        return applyModelRemap(readFileSync(id, 'utf8')).out;
      },
    },
  ],
  server: { fs: { allow: [REPO] } },
});
