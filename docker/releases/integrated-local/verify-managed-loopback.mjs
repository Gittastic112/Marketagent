// For a managed host whose approved loopback transport is provided by a proxy.
// Check the same response inside the installed container before admitting it.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const stage = new URL("../../../output/milestones/integrated-local-contrast-20261207/", import.meta.url);
const { currentPool, verifyInstalled } = await import(new URL("verify-installed.mjs", stage));
const docker = "/Applications/Docker.app/Contents/Resources/bin/docker";
const endpoints = new Map([
  ["http://127.0.0.1:8000/api/readiness", {
    role: "backend",
    command: ["python", "-c", "import sys, urllib.request; print(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(sys.argv[1], timeout=10).read().decode())"],
  }],
  ["http://127.0.0.1:3000/api/auth/readiness", {
    role: "frontend",
    command: ["node", "-e", "require('node:http').get(process.argv[1], r => { if (r.statusCode !== 200) process.exit(1); r.pipe(process.stdout); }).on('error', () => process.exit(1));"],
  }],
]);
const run = (program, args) => execFileSync(program, args, { encoding: "utf8", timeout: 20000 }).trim();

function observe(base) {
  const pool = currentPool(base, (program, args) => {
    if (program !== "curl") return run(program, args);
    const url = args.at(-1);
    const endpoint = endpoints.get(url);
    assert.ok(endpoint, "Unexpected readiness URL");
    const published = run("curl", ["-q", "--fail", "--silent", "--show-error", "--max-time", "10", url]);
    const direct = run(docker, ["exec", "market_intel_" + endpoint.role, ...endpoint.command, url]);
    const body = JSON.parse(published);
    const localBody = JSON.parse(direct);
    if (endpoint.role === "backend") {
      assert.deepEqual(body.data, localBody.data, "Published and container database readiness disagree");
    } else {
      assert.deepEqual(body, localBody, "Published and container authentication readiness disagree");
    }
    return published;
  });
  pool.observation.readiness_transport = "Managed host loopback and direct container loopback agreed for both endpoints.";
  return pool;
}

console.log(JSON.stringify(verifyInstalled(fileURLToPath(stage), observe)));
