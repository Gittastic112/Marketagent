import assert from "node:assert/strict";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { verifyInstalled } from "./verify-installed.mjs";

const mode = process.argv[2];
assert.equal(process.argv.length, 3, "Supply one mode.");
if (mode === "--baseline") {
  throw new Error("The December 6 baseline is frozen in data/reviews/integrated-installed-preservation-20261206.json.");
}
assert.equal(mode,"--verify","Use --verify for the installed release.");
console.log(JSON.stringify(verifyInstalled(dirname(fileURLToPath(import.meta.url)))));
