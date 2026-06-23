import { expect, test } from "vitest";
import { syntheticVector, normalizeVector, cosineSimilarity, contentHashFor } from "../../packages/ai/src/index";

test("contentHashFor is deterministic", () => {
  const hash1 = contentHashFor("test content");
  const hash2 = contentHashFor("  test   content  ");
  expect(hash1).toBe(hash2);
  expect(hash1).toHaveLength(64);
});

test("syntheticVector produces normalized vector", () => {
  const vector = syntheticVector("test content", 128);
  expect(vector).toHaveLength(128);

  const magnitude = Math.sqrt(vector.reduce((sum, val) => sum + val * val, 0));
  expect(magnitude).toBeGreaterThan(0.999);
  expect(magnitude).toBeLessThan(1.001);
});

test("cosineSimilarity works correctly", () => {
  const v1 = [1, 0, 0];
  const v2 = [1, 0, 0];
  const v3 = [0, 1, 0];

  expect(cosineSimilarity(v1, v2)).toBeGreaterThan(0.999);
  expect(cosineSimilarity(v1, v3)).toBeLessThan(0.001);
});

test("normalizeVector handles zero vector", () => {
  const zero = [0, 0, 0];
  const normalized = normalizeVector(zero);
  expect(normalized).toEqual([0, 0, 0]);
});
