import { generateEmbeddings } from "./packages/ai/src/index.js";

async function bench() {
  const inputs = Array.from({ length: 10 }, (_, i) => `This is test sentence number ${i}. It has some content to hash and embed.`);

  console.time("synthetic-embeddings-10");
  await generateEmbeddings(inputs, { forceSynthetic: true });
  console.timeEnd("synthetic-embeddings-10");
}

bench().catch(console.error);
