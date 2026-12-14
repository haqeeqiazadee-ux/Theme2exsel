import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
// @ts-expect-error -- plain ESM build script
import { applyModelRemap } from '../build.mjs';

const DECIDE = resolve(__dirname, '../../../src/lib/ai/routing/decide.ts');

describe('build-time model remap (config/model-remap.json, yousell source untouched)', () => {
  it('maps the chat primary to gpt-oss-120b and every other retired id to gpt-oss-20b', () => {
    const src = readFileSync(DECIDE, 'utf8');
    const { out, replaced } = applyModelRemap(src);
    expect(out).not.toContain("'llama-3.1-8b-instant'");
    expect(out).toMatch(/chat_response: \{\s*model: 'openai\/gpt-oss-120b'/);
    expect(replaced).toEqual([
      expect.objectContaining({ model: 'openai/gpt-oss-120b', count: 1 }),
      expect.objectContaining({ anchor: 'default', model: 'openai/gpt-oss-20b', count: 6 }),
    ]);
  });

  it('fails the build when decide.ts drifts', () => {
    const src = readFileSync(DECIDE, 'utf8');
    expect(() => applyModelRemap(`${src}\nconst extra = 'llama-3.1-8b-instant';`)).toThrow(/model remap drift/);
  });
});
