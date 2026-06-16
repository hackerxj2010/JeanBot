
import { generateEmbeddings } from "./packages/ai/src/index.ts";
import * as fs from "node:fs";

async function verify() {
  const inputs = [
    "Hello world",
    "Performance is key",
    "   Too   many    spaces   ",
    "Special characters: !@#$%^&*()_+"
  ];

  const reference = JSON.parse(fs.readFileSync("synthetic_reference.json", "utf8"));
  const current = await generateEmbeddings(inputs, { forceSynthetic: true });

  if (reference.length !== current.length) {
    console.error(`Length mismatch: reference ${reference.length}, current ${current.length}`);
    process.exit(1);
  }

  for (let i = 0; i < reference.length; i++) {
    const ref = reference[i];
    const cur = current[i];

    if (ref.contentHash !== cur.contentHash) {
      console.error(`Content hash mismatch at index ${i}: expected ${ref.contentHash}, got ${cur.contentHash}`);
      process.exit(1);
    }

    if (ref.values.length !== cur.values.length) {
      console.error(`Vector length mismatch at index ${i}: expected ${ref.values.length}, got ${cur.values.length}`);
      process.exit(1);
    }

    for (let j = 0; j < ref.values.length; j++) {
      if (ref.values[j] !== cur.values[j]) {
        console.error(`Vector value mismatch at index ${i}, dimension ${j}: expected ${ref.values[j]}, got ${cur.values[j]}`);
        process.exit(1);
      }
    }
  }

  console.log("Verification successful! Outputs are bit-for-bit identical.");
}

verify().catch(console.error);
