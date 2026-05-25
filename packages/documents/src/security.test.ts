import { describe, it, expect } from 'vitest';
import { LocalJsonStore } from '../src/index.js';
import path from 'node:path';
import fs from 'node:fs';

describe('LocalJsonStore Security', () => {
  const baseDir = path.resolve('./tmp/test-security-store');
  const store = new LocalJsonStore(baseDir);

  it('should throw error on path traversal attempt with ..', () => {
    expect(() => store.write('../traversal', { hacked: true })).toThrow();
  });

  it('should throw error on path traversal attempt with .', () => {
    expect(() => store.write('./traversal', { hacked: true })).toThrow();
  });

  it('should not allow keys that resolve outside base directory', () => {
    // In case someone tries to be clever with absolute paths if we didn't block them
    // but our toPath blocks any segment that is . or .. and join with baseDir.
    // Actually our implementation throws on ANY segment being . or ..
    expect(() => store.write('valid/../invalid', { hacked: true })).toThrow();
  });
});
