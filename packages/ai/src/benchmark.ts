import { syntheticVector, normalizeVector } from "./index.js";

const ITERATIONS = 100;
const TEXT = "The quick brown fox jumps over the lazy dog. Bolt is optimizing this system for maximum performance.";

async function benchmark() {
  console.log("Starting benchmark...");

  // Warmup
  for (let i = 0; i < 10; i++) {
    syntheticVector(TEXT);
  }

  const start = performance.now();
  for (let i = 0; i < ITERATIONS; i++) {
    syntheticVector(TEXT);
  }
  const end = performance.now();

  console.log(`syntheticVector (${ITERATIONS} iterations): ${(end - start).toFixed(2)}ms`);
  console.log(`Average: ${((end - start) / ITERATIONS).toFixed(4)}ms per vector`);

  const vector = Array.from({ length: 1536 }, () => Math.random());
  const startNorm = performance.now();
  for (let i = 0; i < ITERATIONS * 10; i++) {
    normalizeVector(vector);
  }
  const endNorm = performance.now();

  console.log(`normalizeVector (${ITERATIONS * 10} iterations): ${(endNorm - startNorm).toFixed(2)}ms`);
}

benchmark().catch(console.error);
