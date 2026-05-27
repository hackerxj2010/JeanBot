import { generateEmbeddings } from "./index.js";

async function run() {
  const inputs = Array.from({ length: 10 }, (_, i) => "This is a test sentence number " + i);

  console.time("synthetic_embeddings_10");
  await generateEmbeddings(inputs, { forceSynthetic: true });
  console.timeEnd("synthetic_embeddings_10");

  const singleInput = "A single test sentence";
  console.time("synthetic_embeddings_single_100");
  for (let i = 0; i < 100; i++) {
    await generateEmbeddings([singleInput], { forceSynthetic: true });
  }
  console.timeEnd("synthetic_embeddings_single_100");
}

run().catch(console.error);
