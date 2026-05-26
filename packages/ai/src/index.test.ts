
import { describe, it, expect } from "vitest";
import { generateEmbeddings, embeddingContentHash } from "./index.js";

describe("synthetic embeddings", () => {
  it("should be deterministic", async () => {
    const text = "hello world";
    const [res1] = await generateEmbeddings([text], { forceSynthetic: true });
    const [res2] = await generateEmbeddings([text], { forceSynthetic: true });

    expect(res1.values).toEqual(res2.values);
    expect(res1.contentHash).toBe(embeddingContentHash(text));
  });

  it("should have correct dimensions", async () => {
    const text = "test dimensions";
    const [res] = await generateEmbeddings([text], { forceSynthetic: true });
    expect(res.values).toHaveLength(1536);
    expect(res.dimensions).toBe(1536);
  });

  it("should be normalized", async () => {
    const text = "test normalization";
    const [res] = await generateEmbeddings([text], { forceSynthetic: true });
    const magnitude = Math.sqrt(res.values.reduce((sum, v) => sum + v * v, 0));
    expect(magnitude).toBeCloseTo(1, 7);
  });
});
