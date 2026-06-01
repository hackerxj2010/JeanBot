
import { describe, it, expect } from 'vitest';
import { LocalJsonStore } from './index.js';
import path from 'node:path';

describe('LocalJsonStore traversal', () => {
  const baseDir = path.resolve('tmp/test-store');
  const store = new LocalJsonStore(baseDir);

  it('should throw for simple path traversal', () => {
    const key = '../../traversal-test';
    // @ts-ignore - testing private method
    expect(() => store.toPath(key)).toThrow(/Path traversal attempt detected/);
  });

  it('should throw for absolute paths', () => {
    const key = path.resolve('/etc/passwd');
    // @ts-ignore - testing private method
    expect(() => store.toPath(key)).toThrow(/Absolute paths are not allowed/);
  });

  it('should throw for ".." segments anywhere', () => {
    const key = 'safe/../../traversal-test';
    // @ts-ignore - testing private method
    expect(() => store.toPath(key)).toThrow(/Path traversal attempt detected/);
  });

  it('should handle null bytes by sanitizing (or throwing)', () => {
    const key = 'evil\0file';
    // @ts-ignore - testing private method
    const filePath = store.toPath(key);
    expect(filePath.startsWith(baseDir)).toBe(true);
  });

  it('should handle encoded traversal sequences', () => {
    const key = '%2e%2e%2f%2e%2e%2fetc/passwd';
    // @ts-ignore - testing private method
    const filePath = store.toPath(key);
    expect(filePath.startsWith(baseDir)).toBe(true);
    expect(filePath).not.toContain('..');
  });

  it('should throw for windows-style traversal', () => {
    const key = 'subdir\\..\\..\\evil';
    // @ts-ignore - testing private method
    expect(() => store.toPath(key)).toThrow(/Path traversal attempt detected/);
  });

  it('should allow safe keys', () => {
    const key = 'user1/settings';
    // @ts-ignore - testing private method
    const filePath = store.toPath(key);
    expect(filePath.startsWith(baseDir)).toBe(true);
    expect(filePath.endsWith(path.join('user1', 'settings.json'))).toBe(true);
  });
});
