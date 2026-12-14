import { experimental_transcribe } from 'ai';
import { createGroq } from '@ai-sdk/groq';
import { loadConfig } from './config';

export interface MediaDeps {
  transcribe(audio: Uint8Array, mime: string): Promise<{ text: string }>;
}

/** Built by bootstrap after the process egress guard is installed. No tracing/export hooks. */
export function createMediaDeps(): MediaDeps | null {
  const cfg = loadConfig();
  if (!cfg.media.enabled || !process.env.GROQ_API_KEY) return null;
  const groq = createGroq({ apiKey: process.env.GROQ_API_KEY });
  return {
    async transcribe(audio, mime) {
      const model = groq.transcription(cfg.media.model);
      // ai@6 accepts bytes but guesses MIME, defaulting unknown containers to WAV. Preserve the
      // validated container at the model boundary. Suppress provider warnings (untrusted text),
      // and preserve empty transcripts: ai@6 otherwise throws for the provider's empty string.
      const result = await experimental_transcribe({
        model: {
          specificationVersion: model.specificationVersion,
          provider: model.provider,
          modelId: model.modelId,
          async doGenerate(options) {
            const response = await model.doGenerate({ ...options, mediaType: mime });
            return { ...response, text: response.text || ' ', warnings: [] };
          },
        },
        audio,
        maxRetries: 0,
      });
      return { text: result.text };
    },
  };
}
