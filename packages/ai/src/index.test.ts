import { describe, it, expect } from 'vitest';
import { syntheticVector, cosineSimilarity, normalizeEmbeddingText, embeddingContentHash } from './index.js';

describe('AI Package', () => {
  it('should generate deterministic synthetic vectors', () => {
    const text = "hello world";
    const v1 = syntheticVector(text, 128);
    const v2 = syntheticVector(text, 128);
    expect(v1).toEqual(v2);
    expect(v1.length).toBe(128);
  });

  it('should normalize vectors correctly', () => {
    const text = "test normalization";
    const v = syntheticVector(text, 128);
    const magnitude = Math.sqrt(v.reduce((sum, val) => sum + val * val, 0));
    expect(magnitude).toBeCloseTo(1, 5);
  });

  it('should calculate cosine similarity correctly', () => {
    const v1 = [1, 0, 0];
    const v2 = [1, 0, 0];
    const v3 = [0, 1, 0];

    expect(cosineSimilarity(v1, v2)).toBeCloseTo(1, 5);
    expect(cosineSimilarity(v1, v3)).toBeCloseTo(0, 5);
  });

  it('should handle content hashing', () => {
    const text = "  Space   Test  ";
    const h1 = embeddingContentHash(text);
    const h2 = embeddingContentHash("Space Test");
    expect(h1).toBe(h2);
  });
});
