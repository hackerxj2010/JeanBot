
import { generateEmbeddings } from "./index.js";

async function runBenchmark() {
  const inputs = Array.from({ length: 50 }, (_, i) => `This is some sample text for embedding generation number ${i} to test performance.`);

  console.log("Starting benchmark: 50 synthetic embeddings...");

  // Warmup
  await generateEmbeddings(inputs.slice(0, 5), { forceSynthetic: true });

  const start = Date.now();
  await generateEmbeddings(inputs, { forceSynthetic: true });
  const end = Date.now();

  console.log(`Time taken for 50 embeddings: ${end - start}ms`);
  console.log(`Average time per embedding: ${(end - start) / 50}ms`);
  console.log(`Throughput: ${50 / ((end - start) / 1000)} embeddings/sec`);
}

runBenchmark().catch(console.error);
