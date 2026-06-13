
import { expect, test } from "vitest";
import { generateEmbedding, generateEmbeddings } from "../src/index";

test("synthetic embeddings are deterministic", async () => {
  const text = "Hello world";
  const e1 = await generateEmbedding(text, { forceSynthetic: true });
  const e2 = await generateEmbedding(text, { forceSynthetic: true });

  expect(e1.values).toEqual(e2.values);
  expect(e1.contentHash).toBe(e2.contentHash);
  expect(typeof e1.contentHash).toBe("string");
});

test("synthetic embeddings are different for different inputs", async () => {
  const e1 = await generateEmbedding("input 1", { forceSynthetic: true });
  const e2 = await generateEmbedding("input 2", { forceSynthetic: true });
  expect(e1.values).not.toEqual(e2.values);
  expect(e1.contentHash).not.toBe(e2.contentHash);
});

test("synthetic embeddings have correct dimensions", async () => {
  const text = "Hello world";
  const e = await generateEmbedding(text, { forceSynthetic: true });
  expect(e.values.length).toBe(1536);
  expect(e.dimensions).toBe(1536);
});

test("synthetic embeddings are normalized", async () => {
  const text = "Hello world";
  const e = await generateEmbedding(text, { forceSynthetic: true });
  const magnitude = Math.sqrt(e.values.reduce((sum, v) => sum + v * v, 0));
  expect(magnitude).toBeGreaterThan(0.999);
  expect(magnitude).toBeLessThan(1.001);
});

test("batch embeddings work", async () => {
  const texts = ["hello", "world"];
  const results = await generateEmbeddings(texts, { forceSynthetic: true });
  expect(results.length).toBe(2);
  expect(results[0].contentHash).not.toBe(results[1].contentHash);
});
