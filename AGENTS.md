# BMW X1 F48 Atlas

Use this repository as the starting point for the vehicle, the inspection site and the xDrive simulator. Project history is useful for context. Verify the checkout, assets and live releases before relying on a historical result. Reply in Russian. Use English code, identifiers and commit subjects.

## Start a task

1. Check `git remote -v`, `git status -sb`, `git worktree list` and `git log -1 --oneline`. The repository is `nazarukroman/bmw-x1-f48-atlas`. Some local checkouts have older names. For a new independent task fetch `origin/master` and start a clean worktree from it. When continuing existing work, preserve the current changes and confirm the base.
2. Choose the relevant guide below. Reproduce the problem and save a baseline before editing. Record the commit, route, viewport, camera, light and input method for a visual change.
3. Keep the task scoped. Only one editor should change the Blender master at a time. Coordinate shared GLB outputs with other worktrees. Git cannot combine two sets of Blender edits reliably.

| Task | Start here | Implementation |
| --- | --- | --- |
| Body, cabin, wheels, underside, materials | [MODEL](MODEL.md), [REFERENCES](REFERENCES.md), [Blender log](blender/podium/README.md) | [Master](blender/podium/BMW-X1-F48-xDrive20i.blend), [export](blender/podium/inspect_scene.py), [packing](blender/podium/pack.mjs) |
| Podium, controls, camera, light | [DESIGN](DESIGN.md) | [Routing](src/index.ts), [UI](src/exhibit.ts), [state](src/exhibit-state.ts), [scene](src/exhibit-scene.ts), [studio](src/exhibit-studio.ts) |
| Individual views and photo comparison | [REFERENCES](REFERENCES.md) | [Studies](src/study.ts), [overlays](src/inspection-overlays.ts) |
| xDrive, catalog and simulation | [RESEARCH](RESEARCH.md), [module map](README.md#как-устроена-модель) | [Simulation](src/simulation.ts), [kinematics](src/kinematics.ts), [scene](src/scene.ts), [tests](qa/model.test.ts) |
| Known issues or handoff | [ROADMAP](ROADMAP.md) | Update evidence and acceptance checks for the issue you worked on |
| Release | [DEPLOY](DEPLOY.md) | [Build workflow](.github/workflows/container.yml), then the website rollout in the separate infrastructure repository |

## Local workflow

Use Bun from [.bun-version](.bun-version), pnpm from [package.json](package.json), Node.js 22+ for inspection scripts (tested with 24) and Chrome for browser tests. Run at the repository root.

```sh
pnpm install --frozen-lockfile
bun run dev
```

If a global npm configuration causes `ERR_PNPM_AUTH_INVALID_BASE64`, use `NPM_CONFIG_USERCONFIG=/dev/null npm_config_userconfig=/dev/null PNPM_CONFIG_USERCONFIG=/dev/null pnpm install --frozen-lockfile` for this public dependency set. Keep personal registry settings untouched.

Development runs on http://127.0.0.1:4178/. For code or asset changes, verify the production build as well.

```sh
bun run format:check
bun run lint
bun run test
bun run build
PORT=4198 bun run preview
```

In another terminal, from the same checkout, use the exact preview URL without a trailing slash. The second suite writes to `blender/podium/review` relative to its working directory. Keep routine runs separate from committed comparison images.

```sh
export ATLAS_URL=http://127.0.0.1:4198
bun run test:browser
repo="$PWD"
report_dir=$(mktemp -d)
echo "$report_dir"
(cd "$report_dir" && node "$repo/qa/inspection-browser.mjs")
```

- [Build](scripts/build.ts) runs after type checking and replaces `dist/`. [Browser smoke tests](qa/browser.mjs) write to `qa/screenshots/`. [Inspection tests](qa/inspection-browser.mjs) exercise WebGPU, device loss, camera motion, switching models during a pending redraw and posters. Check the actual screenshots for visual regressions.
- Use WebGPU for visual reviews. Three.js automatically tries WebGL 2 at startup if WebGPU fails. CI runs [one WebGL 2 smoke test](qa/webgl-smoke.mjs) before publication. Skip duplicate visual or per-host WebGL checks. Keep posters usable when neither API works or a running device is lost. Check desktop, touch emulation and keyboard access to changed controls. Distinguish emulation from physical-device testing.
- For model changes deliver the editable master, affected packed exports, sizes, matched views and a browser capture. Preserve names, pivots, layers and independent simulator behavior. Keep unresolved visual discrepancies visible in the handoff.
- For documentation changes validate links, commands and the staged diff. Do not regenerate binary assets to update documentation.

## Publishing and privacy

Keep owner photos, vehicle identifiers, personal paths, credentials and private inventory out of public files, metadata and Git history. Preserve attribution and license terms in [README](README.md#лицензия-модели-кузова). Use the existing English Conventional Commit style and no trailers. Review the exact staged paths before committing.

A push to `master` publishes an image. A website release updates **both Atlas and Meridian** to the same immutable image and verifies both independently. Follow [DEPLOY](DEPLOY.md) for the separate rollout. Report commit, checks, limitations and links to evidence. Keep this file as the agent entry point and [CLAUDE.md](CLAUDE.md) as its one-line import.
