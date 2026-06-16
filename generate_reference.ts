
import { generateEmbeddings } from "./packages/ai/src/index.ts";
import * as fs from "node:fs";

async function run() {
  const inputs = [
    "Hello world",
    "Performance is key",
    "   Too   many    spaces   ",
    "Special characters: !@#$%^&*()_+"
  ];

  const results = await generateEmbeddings(inputs, { forceSynthetic: true });
  fs.writeFileSync("synthetic_reference.json", JSON.stringify(results, null, 2));
  console.log("Reference results saved to synthetic_reference.json");
}

run().catch(console.error);
