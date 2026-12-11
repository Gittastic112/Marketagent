import assert from "node:assert/strict";
import { hash, randomUUID } from "node:crypto";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const dir = dirname(fileURLToPath(import.meta.url));
const root = resolve(dir, "../../..");
const source = readFileSync(join(dir, "sources.json"), "utf8");
const pins = JSON.parse(source);
const predecessor = JSON.parse(readFileSync(join(root, "data/reviews/integrated-contrast-release-20261207.json")));
assert.equal(predecessor.backend.id, pins.parent_image);
const sha = bytes => hash("sha256", bytes);
const docker = process.env.DOCKER_BIN || "docker";
const run = args => execFileSync(docker, args, { encoding: "utf8" }).trim();
const imageId = tag => run(["image", "inspect", "--format", "{{.Id}}", tag]);
const previousManifest = join(root, "output/milestones/integrated-local-contrast-20261207/backend-source.sha256");
const old = existsSync(previousManifest) ? readFileSync(previousManifest, "utf8") : null;
if (old !== null) assert.equal(sha(old), predecessor.backend.source_manifest_sha256);
const names = Object.keys(pins.changes).sort();
assert.deepEqual(names, ["backend/app/api/routers/ingestion.py", "backend/app/services/macro_ingestion.py", "backend/scripts/check_financial_refresh_acceptance.py"]);
const checkedSources = new Map();
let updated = old;
for (const path of names) {
  const p = pins.changes[path];
  const bytes = readFileSync(join(root, path));
  assert.equal(sha(bytes), p.after, path);
  checkedSources.set(path, bytes);
  if (updated === null) continue;
  const line = p.before + "  " + path + "\n";
  assert.equal(updated.split(line).length, 2, "No unique original manifest line for " + path);
  updated = updated.replace(line, p.after + "  " + path + "\n");
}
if (updated !== null) assert.equal(sha(updated), pins.backend_source_manifest_sha256);
assert.equal(imageId(predecessor.backend.tag), pins.parent_image);
const baseSource = run(["image","inspect","--format",'{{index .Config.Labels "org.marketagent.release.inputs.sha256"}}',pins.parent_image]);
assert.equal(baseSource, pins.parent_source_manifest_sha256);
assert.equal(baseSource, predecessor.backend.source_manifest_sha256);
const parentHashes = run(["run","--rm","--pull","never","--network","none","--read-only","--cap-drop","ALL","--entrypoint","sha256sum",pins.parent_image,...names]);
assert.equal(parentHashes, names.map(path => pins.changes[path].before+"  "+path).join("\n"));
const tag = pins.candidate_tag;
const matches = run(["image", "ls", "--no-trunc", "--quiet", tag]);
if (matches) {
  const expected = JSON.parse(readFileSync(join(root,"data/reviews/financial-revision-release-20261207.json")));
  assert.equal(matches, expected.backend.id, "Refusing to replace an existing candidate tag");
  console.log("Verified existing local candidate " + matches);
} else {
  const stage = mkdtempSync(join(tmpdir(), "financial-revision-image-"));
  try {
    // Only the reviewed public modules enter the build context. The installed image supplies everything else.
    for (const path of names) {
      mkdirSync(dirname(join(stage,path)), { recursive: true });
      writeFileSync(join(stage,path), checkedSources.get(path), { mode: 0o644 });
    }
    const dockerfile = [
      "FROM " + predecessor.backend.tag,
      ...names.map(path => "COPY " + path + " /workspace/" + path),
      "LABEL org.marketagent.runtime.parent=" + pins.parent_image,
      "LABEL org.marketagent.release.inputs.sha256=" + pins.backend_source_manifest_sha256,
      "",
    ].join("\n");
    writeFileSync(join(stage, "Dockerfile"), dockerfile);
    const buildTag = "market-intelligence-review-backend:local-unverified-" + randomUUID();
    execFileSync(docker, ["build", "--pull=false", "--network", "none", "--tag", buildTag, stage], { stdio: "inherit", env: {...process.env, DOCKER_BUILDKIT: "0"} });
    assert.equal(imageId(predecessor.backend.tag), pins.parent_image, "Base tag changed during build");
    const layers = id => JSON.parse(run(["image","inspect","--format","{{json .RootFS.Layers}}",id]));
    const baseLayers = layers(pins.parent_image);
    assert.deepEqual(layers(buildTag).slice(0,baseLayers.length),baseLayers,"Unexpected parent layers");
    const receipt = join(root, "data/reviews/financial-revision-release-20261207.json");
    if (existsSync(receipt)) {
      const qualified = JSON.parse(readFileSync(receipt));
      assert.equal(imageId(buildTag), qualified.backend.id, "The new build " + buildTag + " needs separate qualification. The released tag was not selected.");
    }
    assert.equal(run(["image", "ls", "--no-trunc", "--quiet", tag]), "", "Qualified tag appeared during build");
    run(["image","tag",imageId(buildTag),tag]);
    run(["image","rm",buildTag]);
    console.log("Built " + tag + " " + imageId(tag));
  } finally {
    rmSync(stage, {recursive:true, force:true});
  }
}
