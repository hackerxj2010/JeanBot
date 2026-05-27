
import crypto from "node:crypto";

const DEFAULT_EMBEDDING_DIMENSIONS = 1536;

const normalizeText = (value: string) => value.replace(/\s+/g, " ").trim();

const contentHashFor = (value: string) =>
  crypto.hash("sha256", normalizeText(value));

const seededUnitValue = (seed: string, index: number) => {
  const digest = crypto.hash("sha256", `${seed}:${index}`, "buffer");
  const int = digest.readUInt32BE(0);
  return int / 0xffffffff;
};

const normalizeVector = (values: number[]) => {
  if (values.length === 0) {
    return values;
  }

  const magnitude = Math.sqrt(values.reduce((sum, value) => sum + value * value, 0));
  if (magnitude === 0) {
    return values.map(() => 0);
  }

  const invMagnitude = 1 / magnitude;
  return values.map((value) => {
    const normalized = value * invMagnitude;
    return Math.sign(normalized) * Math.round(Math.abs(normalized) * 1e8) / 1e8;
  });
};

const syntheticVector = (text: string, dimensions = DEFAULT_EMBEDDING_DIMENSIONS) => {
  const normalized = normalizeText(text);
  const hash = contentHashFor(normalized);
  return Array.from({
    length: dimensions
  }, (_, index) => {
    const centered = seededUnitValue(hash, index) * 2 - 1;
    return Math.sign(centered) * Math.round(Math.abs(centered) * 1e8) / 1e8;
  });
};

async function main() {
  const text = "Hello world, this is a test for performance benchmarking of synthetic embeddings.";
  const iterations = 100;

  console.log(`Benchmarking ${iterations} synthetic embedding generations...`);
  const start = Date.now();
  for (let i = 0; i < iterations; i++) {
    normalizeVector(syntheticVector(text + i));
  }
  const end = Date.now();
  const duration = end - start;
  console.log(`Duration: ${duration}ms`);
  console.log(`Throughput: ${(iterations / (duration / 1000)).toFixed(2)} embeddings/sec`);
}

main();
