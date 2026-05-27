import { describe, it, expect } from "vitest";
import { generateEmbedding } from "./index.js";

describe("synthetic embeddings", () => {
  it("should be deterministic", async () => {
    const text = "test deterministic";
    const res1 = await generateEmbedding(text, { forceSynthetic: true });
    const res2 = await generateEmbedding(text, { forceSynthetic: true });

    expect(res1.values).toEqual(res2.values);
    expect(res1.contentHash).toBe(res2.contentHash);
  });

  it("should be normalized (magnitude ~1)", async () => {
    const text = "test normalization";
    const res = await generateEmbedding(text, { forceSynthetic: true });

    const magnitude = Math.sqrt(res.values.reduce((sum, v) => sum + v * v, 0));
    expect(magnitude).toBeCloseTo(1, 5);
  });

  it("should have correct dimensions", async () => {
    const text = "test dimensions";
    const res = await generateEmbedding(text, { forceSynthetic: true });
    expect(res.values.length).toBe(1536);
  });

  it("should handle same text with different whitespace identically", async () => {
    const res1 = await generateEmbedding("hello world", { forceSynthetic: true });
    const res2 = await generateEmbedding("  hello   world  ", { forceSynthetic: true });
    expect(res1.values).toEqual(res2.values);
  });
});
