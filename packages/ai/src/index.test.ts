import { describe, expect, it } from "vitest";
import { generateEmbedding } from "./index";

describe("synthetic embeddings", () => {
  it("generates deterministic embeddings for the same input", async () => {
    const text = "test deterministic";
    const e1 = await generateEmbedding(text, { forceSynthetic: true });
    const e2 = await generateEmbedding(text, { forceSynthetic: true });

    expect(e1.values).toEqual(e2.values);
    expect(e1.contentHash).toBe(e2.contentHash);
  });

  it("generates different embeddings for different inputs", async () => {
    const e1 = await generateEmbedding("input one", { forceSynthetic: true });
    const e2 = await generateEmbedding("input two", { forceSynthetic: true });

    expect(e1.values).not.toEqual(e2.values);
  });

  it("produces normalized vectors", async () => {
    const e = await generateEmbedding("test normalization", { forceSynthetic: true });
    const magnitude = Math.sqrt(e.values.reduce((sum, v) => sum + v * v, 0));
    expect(magnitude).toBeCloseTo(1, 5);
  });
});
