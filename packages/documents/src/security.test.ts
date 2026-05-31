import { describe, it, expect, beforeEach, afterEach } from "vitest"
import { LocalJsonStore } from "./index.js"
import path from "node:path"
import fs from "node:fs"
import os from "node:os"

describe("LocalJsonStore Security", () => {
  let tempDir: string
  let store: LocalJsonStore<{ secret: string }>

  beforeEach(() => {
    tempDir = fs.mkdtempSync(path.join(os.tmpdir(), "jeanbot-test-"))
    const storeDir = path.join(tempDir, "store")
    store = new LocalJsonStore(storeDir)
  })

  afterEach(() => {
    fs.rmSync(tempDir, { recursive: true, force: true })
  })

  it("should prevent path traversal via .. segments", () => {
    const sensitiveFile = path.join(tempDir, "sensitive.json")
    fs.writeFileSync(sensitiveFile, JSON.stringify({ secret: "password123" }))

    // This should NOT be able to read the sensitive file outside the store directory
    // It should either return undefined because .. is stripped, or throw an error
    const data = store.read("../sensitive")

    expect(data).toBeUndefined()
  })

  it("should prevent absolute path bypass", () => {
    const sensitiveFile = path.join(tempDir, "absolute.json")
    fs.writeFileSync(sensitiveFile, JSON.stringify({ secret: "absolute-secret" }))

    // Passing an absolute path should throw because of path.isAbsolute(key)
    expect(() => {
      store.read(sensitiveFile.replace(".json", ""))
    }).toThrow(/must be a relative path/)
  })
})
