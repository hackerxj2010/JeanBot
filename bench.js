
import crypto from "node:crypto";

const DEFAULT_EMBEDDING_DIMENSIONS = 1536;
const normalizeText = (value) => value.replace(/\s+/g, " ").trim();

const contentHashFor = (value) =>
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

const syntheticVectorOriginal = (text, dimensions = DEFAULT_EMBEDDING_DIMENSIONS) => {
  const normalized = normalizeText(text);
  const hash = contentHashFor(normalized);
  const values = Array.from({
    length: dimensions
  }, (_, index) => {
    const centered = seededUnitValue(hash, index) * 2 - 1;
    return Number(centered.toFixed(8));
  });
  return normalizeVector(values);
};

// Optimized version
const seededUnitValueOptimized = (seed, index) => {
  const digest = Buffer.from(crypto.hash("sha256", `${seed}:${index}`, "buffer"));
  const int = digest.readUInt32BE(0);
  return int / 0xffffffff;
};

const fastRound8 = (x) => {
  return Math.sign(x) * Math.round(Math.abs(x) * 1e8) / 1e8;
}

const normalizeVectorOptimized = (values) => {
  const len = values.length;
  if (len === 0) return values;

  let sum = 0;
  for (let i = 0; i < len; i++) {
    sum += values[i] * values[i];
  }

  const magnitude = Math.sqrt(sum);
  if (magnitude === 0) {
    return new Array(len).fill(0);
  }

  const result = new Array(len);
  const invMagnitude = 1 / magnitude;
  for (let i = 0; i < len; i++) {
    result[i] = fastRound8(values[i] * invMagnitude);
  }
  return result;
};

const syntheticVectorOptimized = (text, dimensions = DEFAULT_EMBEDDING_DIMENSIONS) => {
  const normalized = normalizeText(text);
  const hash = crypto.hash("sha256", normalized, "hex");

  const values = new Array(dimensions);
  for (let i = 0; i < dimensions; i++) {
    const centered = seededUnitValueOptimized(hash, i) * 2 - 1;
    values[i] = fastRound8(centered);
  }

  return normalizeVectorOptimized(values);
};

const text = "This is a test sentence for benchmarking synthetic vectors.".repeat(10);

console.time("Original");
for (let i = 0; i < 100; i++) {
  syntheticVectorOriginal(text);
}
console.timeEnd("Original");

console.time("Optimized");
for (let i = 0; i < 100; i++) {
  syntheticVectorOptimized(text);
}
console.timeEnd("Optimized");

// Verify results match
const v1 = syntheticVectorOriginal(text);
const v2 = syntheticVectorOptimized(text);
let match = true;
let diffs = 0;
for (let i = 0; i < v1.length; i++) {
  if (v1[i] !== v2[i]) {
    match = false;
    diffs++;
    if (diffs < 10) console.log(`Mismatch at ${i}: ${v1[i]} !== ${v2[i]}`);
  }
}
console.log("Results match:", match, "Diffs:", diffs);
