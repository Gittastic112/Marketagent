# Research expansion image qualification

The release uses the local arm64 backend with the research and extraction dependencies, the matching Next.js dependency image, and the reviewed frontend runtime. The two Dockerfiles pin these images by digest. PostgreSQL keeps its existing image.

From the repository root, verify the released checkout and local images with Node 24 and Docker.

```sh
node docker/releases/research-expansion-20261207/build.mjs --check
```

To build a missing candidate from the frozen source manifests, run the following command. A previously recorded candidate must reproduce its exact image ID to receive the recorded release tag. Build timestamps and Next.js output can change an image ID on a fresh builder, so a divergent rebuild requires separate qualification. An installed candidate is checked against its full manifest on each invocation.

```sh
node docker/releases/research-expansion-20261207/build.mjs --build
```

To compare a new source snapshot independently, use a fresh directory and review both source manifests. `--snapshot` copies no application data into Docker and reads only the allowlisted source trees and explicit files. Source paths, contents, recipe hashes, base images and selectors identify the inputs. With `--build`, a fresh temporary context contains only the frozen files, their manifest and the role's Dockerfile. All build commands run without network access. Runtime checks start disposable containers with read-only filesystems and no service ports. Personal databases and the active Compose selector are outside the packaging workflow.

```sh
node docker/releases/research-expansion-20261207/build.mjs --snapshot --out /path/to/new-snapshot
```

`DOCKER_BIN` can select a Docker binary or local wrapper. `backend-source.sha256` paths are relative to the repository root; `frontend-source.sha256` paths are relative to `frontend/`. The verified image IDs, dependency parent IDs and selector hashes are in `images.json`. The frontend runtime also contains hashes for the generated standalone server, static resources and public files.

For an isolated rehearsal, `--build-backend` or `--build-frontend` verifies and tags one role independently. The combined `--build` publishes the final image receipt after both roles pass.

The operator command starts with a read-only readiness check.

```sh
bash docker/releases/research-expansion-20261207/activate.command --check
```

The separate `--apply` operation changes the running installation. It requires the verified pre-upgrade backup directory and populated rehearsal receipt. An interrupted operation that committed the schema migration resumes with the new code. Database recovery uses the verified backup. See the [operations runbook](../../../docs/operations.md) for installation and recovery.
