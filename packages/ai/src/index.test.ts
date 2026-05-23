import { describe, it, expect } from "vitest";
import { generateEmbeddings, cosineSimilarity, embeddingContentHash, normalizeEmbeddingText } from "./index.js";

describe("@jeanbot/ai", () => {
  it("generates deterministic synthetic embeddings", async () => {
    const text = "test message";
    const [e1] = await generateEmbeddings([text], { forceSynthetic: true });
    const [e2] = await generateEmbeddings([text], { forceSynthetic: true });

    expect(e1.values).toEqual(e2.values);
    expect(e1.values.length).toBe(1536);
    expect(e1.contentHash).toBe(e2.contentHash);
  });

  it("normalizes text correctly", () => {
    expect(normalizeEmbeddingText("  hello   world  ")).toBe("hello world");
  });

  it("calculates cosine similarity correctly", () => {
    const v1 = [1, 0, 0];
    const v2 = [0, 1, 0];
    const v3 = [1, 0, 0];

    expect(cosineSimilarity(v1, v2)).toBe(0);
    expect(cosineSimilarity(v1, v3)).toBeCloseTo(1);
  });

  it("generates different embeddings for different text", async () => {
    const [e1] = await generateEmbeddings(["text 1"], { forceSynthetic: true });
    const [e2] = await generateEmbeddings(["text 2"], { forceSynthetic: true });

    expect(e1.values).not.toEqual(e2.values);
  });
});
