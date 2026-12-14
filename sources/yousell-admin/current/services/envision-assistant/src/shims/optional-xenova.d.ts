// The reused root embedder dynamically imports this optional package. It is not installed or
// enabled in this Groq/Voyage service. Declare its import boundary for standalone type checking;
// this does not supply a runtime implementation or change root src/lib.
declare module '@xenova/transformers' {
  export function pipeline(task: string, model: string, options: { quantized: boolean }): Promise<unknown>;
}
