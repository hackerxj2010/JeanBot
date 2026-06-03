import { generateEmbeddings } from "./packages/ai/src/index.ts";

const text = "The quick brown fox jumps over the lazy dog";
const iterations = 100;

async function run() {
  console.log(`Benchmarking generateEmbeddings (synthetic) with ${iterations} iterations...`);
  // Warmup
  await generateEmbeddings([text], { forceSynthetic: true });

  const start = performance.now();

  for (let i = 0; i < iterations; i++) {
    await generateEmbeddings([text], { forceSynthetic: true });
  }

  const end = performance.now();
  const duration = end - start;

  console.log(`Total duration: ${duration.toFixed(2)}ms`);
  console.log(`Average duration per vector: ${(duration / iterations).toFixed(2)}ms`);
}

run().catch(console.error);
