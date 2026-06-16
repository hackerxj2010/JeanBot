
import { generateEmbeddings } from "./packages/ai/src/index.ts";

async function benchmark() {
  const inputs = Array.from({ length: 100 }, (_, i) => `This is sample text number ${i} for benchmarking synthetic vector generation.`);

  console.log("Starting benchmark...");
  const start = Date.now();

  await generateEmbeddings(inputs, { forceSynthetic: true });

  const end = Date.now();
  console.log(`Generated 100 synthetic embeddings in ${end - start}ms`);
}

benchmark().catch(console.error);
