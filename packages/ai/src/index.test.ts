import { describe, it, expect } from "vitest";
import { generateEmbedding, cosineSimilarity } from "./index.js";

describe("@jeanbot/ai", () => {
  it("should generate a synthetic embedding", async () => {
    const text = "hello world";
    const embedding = await generateEmbedding(text, { forceSynthetic: true });

    expect(embedding.provider).toBe("synthetic");
    expect(embedding.values).toHaveLength(1536);
    expect(embedding.contentHash).toBeDefined();

    // Magnitude should be approximately 1
    const magnitude = Math.sqrt(embedding.values.reduce((sum, v) => sum + v * v, 0));
    expect(magnitude).toBeGreaterThan(0.999);
    expect(magnitude).toBeLessThan(1.001);
  });

  it("should be deterministic for the same input", async () => {
    const text = "deterministic test";
    const e1 = await generateEmbedding(text, { forceSynthetic: true });
    const e2 = await generateEmbedding(text, { forceSynthetic: true });

    expect(e1.values).toEqual(e2.values);
    expect(e1.contentHash).toBe(e2.contentHash);
  });

  it("should calculate cosine similarity correctly", () => {
    const v1 = [1, 0, 0];
    const v2 = [1, 0, 0];
    const v3 = [0, 1, 0];
    const v4 = [-1, 0, 0];

    expect(cosineSimilarity(v1, v2)).toBeCloseTo(1);
    expect(cosineSimilarity(v1, v3)).toBeCloseTo(0);
    expect(cosineSimilarity(v1, v4)).toBeCloseTo(-1);
  });
});
