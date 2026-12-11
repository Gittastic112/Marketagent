// Only the historical postcheck acquires a directory lock. Its original bytes
// are reproducible from these small differences in the release template.
const december6Lock = `  // Serialize the observation and publication with the installer's apply and rollback.
  try { mkdirSync(lock); } catch (err) {
    if (err.code === "EEXIST") throw new Error("Maintenance or another postcheck is in progress. Retry after it completes.");
    throw err;
  }
  const unlock = () => rmdirSync(lock);
`;
const selectedLock = `  const lease = acquirePostcheckLock(lock);
  const unlock = () => lease.release();
`;

export function releaseSource(name, source, publicName, historical) {
  const code=source.replaceAll("@PUBLIC_RELEASE@",publicName);
  if(name!=="verify-installed.mjs") return code;
  const imports=historical ? 'import { existsSync, mkdirSync, readFileSync, rmdirSync, statfsSync } from "node:fs";'
    : 'import { existsSync, readFileSync, statfsSync } from "node:fs";\nimport { acquirePostcheckLock } from "./postcheck-lock.mjs";';
  return code.replace("/* @POSTCHECK_IMPORTS@ */",imports)
    .replace("@DOCKER_HEALTH@", historical ? "{{if .State.Health}}{{.State.Health.Status}}{{end}}" : '{{with (index .State "Health")}}{{.Status}}{{end}}')
    .replace("/* @ACQUIRE_POSTCHECK_LOCK@ */",historical ? december6Lock : selectedLock)
    .replace("/* @EXTRA_POSTCHECK_FILE@ */",historical ? "" : ',"postcheck-lock.mjs"')
    .replace("/* @POSTCHECK_FILE_COUNT@ */",historical ? "3" : "4")
    .replace("/* @CHECK_LOCK_OWNER@ */",historical ? "" : "    lease.assertHeld();\n");
}
