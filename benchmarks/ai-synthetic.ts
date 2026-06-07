import { generateEmbeddings } from "../packages/ai/src/index.js";

async function run() {
  const inputs = Array.from({ length: 100 }, (_, i) => `This is a test input number ${i} for synthetic embeddings optimization benchmark.`);

  console.log("Starting benchmark for 100 synthetic embeddings...");
  const start = Date.now();
  await generateEmbeddings(inputs, { forceSynthetic: true });
  const end = Date.now();
  console.log(`Finished in ${end - start}ms`);
}

run().catch(console.error);
