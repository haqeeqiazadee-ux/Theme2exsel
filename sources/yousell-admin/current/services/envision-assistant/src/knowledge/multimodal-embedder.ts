// NEW (card C1 section 4): yousell src/lib/ai/rag/embedders/ has no multimodal embedder (jina,
// voyage text, bge-m3 only; vlm/ adapters are SigLIP/Marqo feature extractors on the legacy HF
// endpoint, never proven live). This is the minimum wrapper for Voyage `voyage-multimodal-3`, on the
// SAME client pattern as yousell embedders/voyage.ts createVoyageEmbedder(): VOYAGE_API_KEY bearer,
// one POST per batch, `input_type`, index-ordered vectors, dimension check, errors that never echo the
// key. Endpoint: https://api.voyageai.com/v1/multimodalembeddings; an input is
// {content: [{type: 'image_url', image_url}]} or {content: [{type: 'image_base64', image_base64}]}.
// The model's output is fixed at 1024 dimensions.

export type ImageInput = { readonly kind: 'url'; readonly url: string } | { readonly kind: 'base64'; readonly dataUrl: string };

export interface ImageEmbedder {
  readonly name: string;
  readonly dim: number;
  embedImages(images: readonly ImageInput[]): Promise<number[][]>;
}

interface VoyageMmResponse {
  data?: Array<{ embedding: number[]; index: number }>;
  detail?: string;
  error?: string;
}

const DATA_URL = /^data:image\/(jpeg|png|webp|gif);base64,[A-Za-z0-9+/=]+$/;

export function createVoyageMultimodalEmbedder(opts: {
  model?: string;
  dim?: number;
  inputType: 'query' | 'document';
  apiKey?: string;
  fetchFn?: typeof fetch;
}): ImageEmbedder {
  const model = opts.model ?? 'voyage-multimodal-3';
  const dim = opts.dim ?? 1024;
  return {
    name: `voyage-mm:${model}:${opts.inputType}`,
    dim,
    async embedImages(images) {
      if (images.length === 0) return [];
      const apiKey = opts.apiKey ?? process.env.VOYAGE_API_KEY;
      if (!apiKey) throw new Error('VOYAGE_API_KEY not configured');
      const inputs = images.map((im) => {
        if (im.kind === 'url') {
          if (!/^https:\/\//.test(im.url)) throw new Error('voyage-mm: image url must be https');
          return { content: [{ type: 'image_url', image_url: im.url }] };
        }
        if (!DATA_URL.test(im.dataUrl)) throw new Error('voyage-mm: image must be a base64 data URL (jpeg/png/webp/gif)');
        return { content: [{ type: 'image_base64', image_base64: im.dataUrl }] };
      });
      const res = await (opts.fetchFn ?? fetch)('https://api.voyageai.com/v1/multimodalembeddings', {
        method: 'POST',
        headers: { Authorization: `Bearer ${apiKey}`, 'Content-Type': 'application/json' },
        body: JSON.stringify({ inputs, model, input_type: opts.inputType, truncation: true }),
      });
      if (!res.ok) throw new Error(`voyage-mm http ${res.status}`);
      const data = (await res.json()) as VoyageMmResponse;
      if (data.error || data.detail) throw new Error('voyage-mm error');
      const out = new Array<number[]>(images.length);
      for (const r of data.data ?? []) {
        if (r.index >= 0 && r.index < images.length) {
          if (r.embedding.length !== dim) throw new Error(`voyage-mm: got ${r.embedding.length}-d, expected ${dim}`);
          out[r.index] = r.embedding;
        }
      }
      for (let i = 0; i < out.length; i++) if (!out[i]) throw new Error(`voyage-mm: missing embedding ${i}`);
      return out;
    },
  };
}
