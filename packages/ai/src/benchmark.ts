import { generateEmbeddings } from "./index.js";

async function main() {
  const inputs = Array.from({ length: 100 }, (_, i) => `This is a sample text for embedding generation number ${i}. It should be long enough to provide some work for the hashing algorithm.`);

  console.log("Starting benchmark for synthetic embeddings (100 iterations)...");

  // Warmup
  await generateEmbeddings(inputs.slice(0, 10), { forceSynthetic: true });

  const start = Date.now();
  await generateEmbeddings(inputs, { forceSynthetic: true });
  const end = Date.now();

  const duration = end - start;
  const throughput = (inputs.length / (duration / 1000)).toFixed(2);

  console.log(`Duration: ${duration}ms`);
  console.log(`Throughput: ${throughput} embeddings/sec`);
}

main().catch(console.error);
