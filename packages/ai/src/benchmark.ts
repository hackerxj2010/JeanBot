import { generateEmbedding } from "./index";

async function benchmark() {
  const text = "This is a test sentence for benchmarking synthetic embeddings.";
  const iterations = 100;

  console.log(`Benchmarking generateEmbedding (synthetic) with ${iterations} iterations...`);

  const start = Date.now();
  for (let i = 0; i < iterations; i++) {
    await generateEmbedding(`${text} ${i}`, { forceSynthetic: true });
  }
  const end = Date.now();

  const totalMs = end - start;
  const avgMs = totalMs / iterations;
  console.log(`Total time: ${totalMs}ms`);
  console.log(`Average time per embedding: ${avgMs.toFixed(2)}ms`);
  console.log(`Throughput: ${(1000 / avgMs).toFixed(2)} embeddings/sec`);
}

benchmark().catch(console.error);
