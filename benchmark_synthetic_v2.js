import crypto from "node:crypto";

const DEFAULT_EMBEDDING_DIMENSIONS = 1536;

const normalizeText = (value) => value.replace(/\s+/g, " ").trim();

const contentHashForOrig = (value) =>
  crypto.createHash("sha256").update(normalizeText(value)).digest("hex");

const seededUnitValue = (seed, index) => {
  const digest = crypto.createHash("sha256").update(`${seed}:${index}`).digest();
  const int = digest.readUInt32BE(0);
  return int / 0xffffffff;
};

const normalizeVector = (values) => {
  if (values.length === 0) {
    return values;
  }

  const magnitude = Math.sqrt(values.reduce((sum, value) => sum + value * value, 0));
  if (magnitude === 0) {
    return values.map(() => 0);
  }

  return values.map((value) => Number((value / magnitude).toFixed(8)));
};

const syntheticVectorOrig = (text, dimensions = DEFAULT_EMBEDDING_DIMENSIONS) => {
  const normalized = normalizeText(text);
  const hash = contentHashForOrig(normalized);
  const values = Array.from({
    length: dimensions
  }, (_, index) => {
    const centered = seededUnitValue(hash, index) * 2 - 1;
    return Number(centered.toFixed(8));
  });
  return normalizeVector(values);
};

// Optimized version
const HAS_CRYPTO_HASH = typeof crypto.hash === 'function';

const contentHashForOpt = (value) => {
  if (HAS_CRYPTO_HASH) {
    return crypto.hash("sha256", normalizeText(value), "hex");
  }
  return crypto.createHash("sha256").update(normalizeText(value)).digest("hex");
};

const syntheticVectorOpt = (text, dimensions = DEFAULT_EMBEDDING_DIMENSIONS) => {
  const hash = contentHashForOpt(text);
  const values = new Array(dimensions);
  for (let i = 0; i < dimensions; i++) {
    let int;
    if (HAS_CRYPTO_HASH) {
      const digest = crypto.hash("sha256", `${hash}:${i}`, "buffer");
      int = ((digest[0] << 24) | (digest[1] << 16) | (digest[2] << 8) | digest[3]) >>> 0;
    } else {
      const digest = crypto.createHash("sha256").update(`${hash}:${i}`).digest();
      int = digest.readUInt32BE(0);
    }
    const centered = (int / 0xffffffff) * 2 - 1;
    values[i] = Number(centered.toFixed(8));
  }
  return normalizeVector(values);
};

const text = "Performance is a feature";
const iterations = 100;

console.log("Starting benchmark...");

// Warmup
syntheticVectorOrig(text);
syntheticVectorOpt(text);

const startOrig = performance.now();
for (let i = 0; i < iterations; i++) {
  syntheticVectorOrig(text);
}
const endOrig = performance.now();
console.log(`Original: ${(endOrig - startOrig).toFixed(2)}ms for ${iterations} vectors (${((endOrig - startOrig) / iterations).toFixed(2)}ms/vector)`);

const startOpt = performance.now();
for (let i = 0; i < iterations; i++) {
  syntheticVectorOpt(text);
}
const endOpt = performance.now();
console.log(`Optimized: ${(endOpt - startOpt).toFixed(2)}ms for ${iterations} vectors (${((endOpt - startOpt) / iterations).toFixed(2)}ms/vector)`);

// Verify correctness
const v1 = syntheticVectorOrig(text);
const v2 = syntheticVectorOpt(text);
let match = v1.length === v2.length;
if (match) {
  for (let i = 0; i < v1.length; i++) {
    if (v1[i] !== v2[i]) {
      match = false;
      console.log(`Mismatch at index ${i}: ${v1[i]} !== ${v2[i]}`);
      break;
    }
  }
}
console.log(`Vectors match: ${match}`);
