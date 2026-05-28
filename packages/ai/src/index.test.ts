import { describe, it, expect } from "vitest";
import { generateEmbedding, cosineSimilarity, normalizeEmbeddingText } from "./index.js";

describe("@jeanbot/ai", () => {
  it("generates deterministic synthetic embeddings", async () => {
    const text = "Hello, world!";
    const first = await generateEmbedding(text, { forceSynthetic: true });
    const second = await generateEmbedding(text, { forceSynthetic: true });

    expect(first.values).toEqual(second.values);
    expect(first.contentHash).toBe(second.contentHash);
  });

  it("produces normalized synthetic vectors", async () => {
    const text = "Performance is key";
    const record = await generateEmbedding(text, { forceSynthetic: true });

    const magnitude = Math.sqrt(record.values.reduce((sum, v) => sum + v * v, 0));
    expect(magnitude).toBeCloseTo(1, 6);
  });

  it("calculates cosine similarity correctly", () => {
    const v1 = [1, 0, 0];
    const v2 = [0, 1, 0];
    const v3 = [1, 1, 0];

    expect(cosineSimilarity(v1, v1)).toBeCloseTo(1, 6);
    expect(cosineSimilarity(v1, v2)).toBeCloseTo(0, 6);
    expect(cosineSimilarity(v1, v3)).toBeCloseTo(1 / Math.sqrt(2), 6);
  });

  it("normalizes text consistently", () => {
    const input = "  multi  \n  space  ";
    expect(normalizeEmbeddingText(input)).toBe("multi space");
  });
});
