import { describe, expect, it } from "vitest";
import {
  normalizeEmbeddingText,
  embeddingContentHash,
  generateEmbedding
} from "./index.js";

// We'll test the internal functions by calling the exported ones
// or we can export them for testing.
// Since they are not currently exported, I'll test via generateEmbedding with forceSynthetic.

describe("@jeanbot/ai", () => {
  describe("synthetic embeddings", () => {
    it("should generate deterministic vectors for the same input", async () => {
      const text = "The quick brown fox";
      const r1 = await generateEmbedding(text, { forceSynthetic: true });
      const r2 = await generateEmbedding(text, { forceSynthetic: true });

      expect(r1.values).toEqual(r2.values);
      expect(r1.contentHash).toBe(r2.contentHash);
      expect(r1.dimensions).toBe(1536);
    });

    it("should generate different vectors for different inputs", async () => {
      const r1 = await generateEmbedding("input one", { forceSynthetic: true });
      const r2 = await generateEmbedding("input two", { forceSynthetic: true });

      expect(r1.values).not.toEqual(r2.values);
      expect(r1.contentHash).not.toBe(r2.contentHash);
    });

    it("should handle text normalization consistently", async () => {
      const r1 = await generateEmbedding("  extra  spaces  ", { forceSynthetic: true });
      const r2 = await generateEmbedding("extra spaces", { forceSynthetic: true });

      expect(r1.values).toEqual(r2.values);
      expect(r1.contentHash).toBe(r2.contentHash);
    });

    it("should have unit magnitude (normalized)", async () => {
      const record = await generateEmbedding("test magnitude", { forceSynthetic: true });
      const magnitude = Math.sqrt(record.values.reduce((sum, v) => sum + v * v, 0));
      // Due to toFixed(8) it might be slightly off from 1.0 but should be very close
      expect(magnitude).toBeGreaterThan(0.999999);
      expect(magnitude).toBeLessThan(1.000001);
    });
  });

  describe("normalization", () => {
    it("should normalize text", () => {
      expect(normalizeEmbeddingText("  foo   bar  ")).toBe("foo bar");
    });

    it("should produce consistent content hashes", () => {
      const h1 = embeddingContentHash("hello world");
      const h2 = embeddingContentHash("  hello   world  ");
      expect(h1).toBe(h2);
      expect(h1).toHaveLength(64); // SHA-256 hex
    });
  });
});
