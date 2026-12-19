# Troubleshooting

### Voice not working
1. Check `stt.enabled: true` in config.yaml
2. Verify provider: `pip install faster-whisper` or set API key
3. In gateway: `/restart`. In CLI: exit and relaunch.

### Tool not available
1. `hermes tools` — check if toolset is enabled for your platform
2. Some tools need env vars (check `.env`)
3. `/reset` after enabling tools

### Model/provider issues
1. `hermes doctor` — check config and dependencies
2. `hermes auth` — re-authenticate OAuth providers (or `hermes auth add <provider>`)
3. Check `.env` has the right API key
4. **Copilot 403**: `gh auth login` tokens do NOT work for Copilot API. You must use the Copilot-specific OAuth device code flow via `hermes model` → GitHub Copilot.

### Changes not taking effect
- **Tools/skills:** `/reset` starts a new session with updated toolset
- **Config changes:** In gateway: `/restart`. In CLI: exit and relaunch.
- **Code changes:** Restart the CLI or gateway process

### Skills not showing
1. `hermes skills list` — verify installed
2. `hermes skills config` — check platform enablement
3. Load explicitly: `hermes -s name` (or the skill's own `/<name>` slash command)

### Gateway issues
Check logs first:
```bash
grep -i "failed to send\|error" ~/.hermes/logs/gateway.log | tail -20
```

Common gateway problems:
- **Gateway dies on SSH logout**: Enable linger: `sudo loginctl enable-linger $USER`
- **Gateway dies on WSL2 close**: WSL2 requires `systemd=true` in `/etc/wsl.conf` for systemd services to work. Without it, gateway falls back to `nohup` (dies when session closes).
- **Gateway crash loop**: Reset the failed state: `systemctl --user reset-failed hermes-gateway`

### Platform-specific issues
- **Discord bot silent**: Must enable **Message Content Intent** in Bot → Privileged Gateway Intents.
- **Slack bot only works in DMs**: Must subscribe to `message.channels` event. Without it, the bot ignores public channels.
- **Windows-specific issues** (`Alt+Enter` newline, WinError 10106, UTF-8 BOM config, line endings): see `references/windows-quirks.md`.

### Auxiliary models not working
If `auxiliary` tasks (vision, compression, session_search) fail silently, the `auto` provider can't find a backend. Either set `OPENROUTER_API_KEY` or `GOOGLE_API_KEY`, or explicitly configure each auxiliary task's provider:
```bash
hermes config set auxiliary.vision.provider <your_provider>
hermes config set auxiliary.vision.model <model_name>
```

### QQ Bot multi-profile setup
Hermes QQ Bot supports only one account per profile (QQ_APP_ID + QQ_CLIENT_SECRET). To run multiple QQ Bots:
1. `hermes profile create <name>` — creates isolated profile
2. Copy API keys from default `.env` to `~/.hermes/profiles/<name>/.env`
3. Add `QQ_APP_ID` and `QQ_CLIENT_SECRET` to the new profile's `.env`
4. `hermes gateway restart --yes` — loads new profile as independent QQ Bot

### "Reset permissions" / auto-approving everything
See `references/security-privacy.md` — wipe the "Always allow" stores, don't touch yolo mode.

### Stuck or aborted `hermes update`
Diagnose before re-running: a killed update can already be at the new commit while only its completion tail is missing.
```bash
export PATH="/usr/bin:$PATH"   # stale Homebrew git may be x86-only on arm64 ("Bad CPU type"); Apple git is universal
hermes --version                # compare local sha/version against the release tag
hermes update --check
```
- `git ls-remote` exit 128 during `--check` with a valid remote is a PATH problem, not network: the updater shells out to `git` from PATH.
- A detached HEAD (`## HEAD (no branch)`) after a git install is normal — don't check out a branch mid-update.
- A re-run replays every expensive dependency step and can hang again at `Preparing Node dependencies…`; `--no-gateway-restart` does not avoid it. Don't loop more than twice.
- macOS has no `timeout` binary — wrapping the update in it exits 127 without running. Use the terminal tool's own timeout or a background job with notification.
- `Preparing Node dependencies…` hanging is almost always a **stale `.cache/node-deps.lock`**, not a registry outage. Check the network first: `curl -s -o /dev/null -w "%{http_code} %{time_total}s\n" -m 8 https://registry.npmjs.org/` — a 200 in ~1s means the network is fine and the lock is the culprit. The lock file is `{"token":…,"pid":…,"host":…}`; `node-deps.mjs` refreshes its mtime from a heartbeat worker (~1s), treats it stale after 30s, and a waiter gives up after 10 minutes. A SIGKILLed updater leaves the file behind, so each retry freezes until that cap — `--no-gateway-restart` does NOT bypass it.
- A long-lived `npm exec @playwright/mcp@latest` process under the gateway is its normal MCP server, not the hung update. Don't kill it as a "fix".
- An update that exits 0 after printing only the channel lines, writes no new `update_*.json` receipt in `~/.hermes/logs/update_receipts/`, and leaves the code unchanged usually died on a **stale `.git/hermes-update.lock`** from a previous run: read the pid in it, confirm with `ps -p <pid>` that the owner is dead, delete the lock, then re-run (recovery step 2 below).
- A mid-update `Resolving Python dependencies failed` line (e.g. a timed-out PyPI simple-index fetch) followed by a retry `✓ Resolving…` is normal — the updater retries dependency resolution on its own. Judge the run by its final exit code in the log, not by the first failure line; redirect long updates to a log file (`… > ~/.hermes/logs/update.log 2>&1; echo EXIT=$? >> log`) and poll the log tail.
- `--check` reporting `Channel read unavailable` for canary does not prove the channel is ahead or broken. Cross-check the GitHub releases API (`curl -s "https://api.github.com/repos/NousResearch/hermes-agent/releases?per_page=10"`) — if the newest prerelease tag equals the local canary tag from `git describe --tags`, the local canary build is already current.

Recovery once the update PID is dead but state remains:
1. Check `.cache/node-deps.lock` (and `.cache/node-deps.lock.guard`): if its `pid` is dead and no `node-deps.mjs` / `node-deps-heartbeat.mjs` process is running, delete both. This is the lock that freezes `Preparing Node dependencies…`.
2. Confirm the PID in `.git/hermes-update.lock` is dead, then delete that lock — a dead owner means the marker is stale, not held. Prefer `lsof <lockfile>` over trusting the PID written inside it: the PID can be recycled by an unrelated process, and a live updater rewrites the file between your two checks.
3. Delete `source-completion-pending` under `~/.hermes/installs/<install-key>/`; that file is what makes every launch print `a source update is unfinished`.
4. In `~/.hermes/logs/update_receipts/`, set each `outcome: running` receipt with `finished_at: null` to `outcome: interrupted` plus a `finished_at` timestamp, and repoint `latest.json` at the newest receipt.
5. Verify: `hermes --version` prints no warning and `hermes update --check` says `Up to date with the latest release`. A detached HEAD and already-current node_modules are fine — the code landed even if the completion tail never ran.
6. Run `hermes gateway status` — require `Service definition matches the current Hermes install` and launchd supervision. A dead health endpoint alone is not proof the update failed.

### Update applied but the build follow-up still fails ("Desktop app build owed: desktop dependencies failed")

The code update can succeed while its post-update build tail fails; a failed tail re-arms `source-completion-pending`, so every launch then prints `a source update could not be finished automatically (N attempts)`. That warning is about the tail, not about the code — read the receipt before assuming nothing changed.

1. Read the newest receipt in `~/.hermes/logs/update_receipts/`: `outcome`, `exit_code`, `stop_reason`, and the `followups` array. `outcome: success` plus a `build` follow-up means the checkout is at the new version and only the desktop build is owed.
2. Confirm the code independently: `git -C ~/.hermes/hermes-agent rev-parse --short HEAD` must equal the receipt's `post_update.sha` (first 8 chars), and the GitHub releases API must show that tag as the latest stable.
3. If a `build` follow-up failed, suspect a toolchain mismatch before the network. The repo pins its toolchain in `pm/lock.json` (pnpm 12.x, node >=26) while the system often has node 22 and pnpm 11. With the wrong pnpm the install is silently partial: `apps/desktop/node_modules` holds a handful of entries, `@nous-research/ui` resolves but its `dist/` contains one file, and the web build dies with `TS2307: Cannot find module '@nous-research/ui/ui/components/button'`. `ERR_PNPM_UNSUPPORTED_ENGINE` or an `engines.node` complaint is the same diagnosis — a toolchain signal, not a broken lockfile; do not edit version ranges to silence it.
   - Use the pinned binaries the install already ships: `~/.hermes/tools/node-<ver>-darwin-arm64/bin/node` and `~/.hermes/tools/pnpm-<ver>-darwin-arm64/pnpm`, put node's bin first on PATH, then run `pnpm install --frozen-lockfile` at the repo root. A partial install is the symptom to look for, not proof the registry is down.
4. Prove the web side by rebuilding: `node scripts/build/web.mjs --source <repo> --icons <repo> --out <repo>/hermes_cli/web_dist` must exit 0.
5. Desktop also needs its Electron runtime at `apps/desktop/node_modules/electron/dist/electron`. If it is absent and you never launch the desktop app, the correct fix is `hermes uninstall --gui` so future updates stop building it — not deleting the pending marker, which would hide a genuinely owed build. If you do use it, build+sign via the manual-pack procedure in the next subsection (pack alone skips Hermes' signing step) and only then clear `source-completion-pending`.

### The updater's own pnpm install can cover fewer workspace projects than exist

Distinct from the toolchain mismatch above (wrong pnpm version on PATH). Here the updater runs the pinned pnpm but with a workspace scope that comes back as `Scope: N of M workspace projects` with N < M — the install is then partial by construction, and the missing project's devDependencies (Electron, `@nous-research/ui`) never land. Error looks like `Cannot find module .../electron/install.js` or `TS2307 ... '@nous-research/ui/...'` while the log still prints `Done in Xs` and `+N packages`.

1. Read the `Scope: N of M workspace projects` line in the updater log. N < M is the diagnosis; the registry and the lockfile are not implicated.
2. Pre-install at the repo root with the pinned toolchain so every workspace project is resolved: `~/.hermes/tools/node-26.12.1-darwin-arm64/bin` first on PATH, then `npx -y pnpm@12.15.0 install`. A `--filter` scoped to one package is a trap — a path that doesn't match the workspace name silently installs 0 projects and still exits 0.
3. Prove the artifacts exist rather than trusting exit 0: `node_modules/.pnpm/electron@<ver>*/node_modules/electron/install.js` present and `apps/desktop/node_modules` non-empty.
4. Re-run `hermes update --yes` once; the updater then reuses the installed tree. If it still fails, read the newest receipt's `followups` before a third attempt — every run redoes the expensive install step.
5. Verify by state, not exit code: `install-stamp.json` `commit` equals `git rev-parse HEAD`, `source-completion-pending` is gone, `hermes --version` prints no warning. Exit 0 with the marker present means only the tail is owed — fix the build step, not another full update.

### Desktop build still owed after toolchain + scope fixes: the two pnpm stores diverge

Symptom: every `hermes update` ends `Desktop app build owed: desktop dependencies failed`, and the tail shows `electron-runtime: preparing locked Electron …` followed by `Cannot find module '…/node_modules/.pnpm/electron@<ver>_supports-color@<ver>/node_modules/electron/install.js'`. Retrying, deleting the store index rows, re-fetching the tarball, and rsync-merging the other store all reproduce it — yet a scratch `pnpm add electron@<ver>` clones the full package. Two traps explain the false passes:

- **Hermes does not use the default pnpm store.** `pm/packages.py:pnpm_env()` sets `pnpm_config_store_dir` (plus cache/state) under `~/.hermes/cache/pnpm/` for its children. `npm_config_store_dir` is ignored by pnpm 12 — a manual run with that variable silently uses `~/Library/pnpm/store` and passes, proving nothing about the update path. Always replicate the update env exactly: `pnpm_config_store_dir=$HOME/.hermes/cache/pnpm/store`.
- **Scratch success ≠ repo success.** A fresh scratch project clones electron completely from the same store; the repo's frozen, filtered workspace install clones only a subset (in one observed case just `checksums.json`, `electron.d.ts`, `package.json` — no `install.js`/`cli.js`/`index.js`). Judge only by the repo-context test: `pnpm_config_store_dir=… node scripts/build/node-deps.mjs --source <repo> --reuse --reinstall --workspace ui-tui --workspace web --workspace apps/desktop` must exit 0.

Fix that worked: point the Hermes store at the known-good default store and verify before deleting anything:

```bash
mv ~/.hermes/cache/pnpm/store/v11 ~/.hermes/cache/pnpm/store/v11-hermes-backup-orig
ln -s ~/Library/pnpm/store/v11 ~/.hermes/cache/pnpm/store/v11
# repo-context retest above must print electron-runtime preparing … then EXIT=0
# then: hermes update --yes  →  update log contains zero "Desktop app build owed" lines
# verify state, not exit codes: `hermes update --check` says Up to date with NO
# "a source update is unfinished" warning, and _packaged_desktop_current_for_head() is True
```

Delete the renamed backup store only after that verification passes; keep an `index.db` copy in scratch until then.

Manual desktop rebuild (bypass when node-deps is owed but the restored tree is intact): with the pinned node/pnpm first on PATH, `pnpm run pack` inside `apps/desktop` builds and packs (`builder --dir`) but does **not** sign. Replicate Hermes' own signing by importing `_desktop_macos_local_codesign` from `hermes_cli.main_desktop` against `apps/desktop/release/mac-arm64/Hermes.app`, then require `codesign --verify --deep --strict` to pass. The running desktop instance keeps the old binary until relaunch — build and sign first, then get the user's explicit go-ahead before killing the main PID they are chatting through; a kill without consent is blocked and must not be retried around the guard.

First, when the question is just "is it actually current?", `hermes update --plan` is read-only: it prints the install target and every running service with its commit and whether a restart is owed.

### Release channel: stable → canary → main

Check first:
```bash
hermes --version                        # prints channel + local sha, e.g. "v0.23.6+1649.g709cf16 · canary"
hermes update --check --channel canary  # prints the selected release sha, or "Up to date"
```
`--set-channel` takes the channel as its value (a bare `--set-channel` is a usage error), and the choice persists per install under `update.installs.<install-id>` in config.yaml. `--check` alone does not switch.

Switching is **two separate commands**: `--set-channel` is metadata-only — it persists the channel, prints the channel line plus a backup warning, and exits 0 without updating anything (no receipt, code unchanged). Follow it with a plain update run:
```bash
hermes update --set-channel canary --yes   # persists the channel only; exits without updating
hermes update --yes                        # actually pulls and installs (add --no-gateway-restart when run from inside the gateway)
hermes --version                        # version string and channel must show the new sha
cd ~/.hermes/hermes-agent && git describe --tags && git status --porcelain
```
Expect the new release tag in the version string, `git describe` on the new commit, clean tree. Detached HEAD is normal for a git install. The same two-step applies to rolling back to stable.

Before switching canary → stable, verify the direction of travel: `git merge-base --is-ancestor HEAD <stable-tag>` — if the local canary commit is an ancestor of the stable tag, the switch is a forward upgrade in code terms, not a downgrade, whatever the generic "older stable release" warning says.

The restart gate is the part that bites: the run ends with "Gateway restart still owed" and the fleet check showing the old commit. The agent's own process tree is inside the gateway, so `hermes gateway restart`, `launchctl kickstart`, and even `launchctl bootstrap` of a helper job are blocked ("cannot restart... from inside the gateway process"; the guard explicitly says not to work around it). Don't try to evade it — run `hermes gateway restart` from a terminal outside Hermes (the user's Terminal) or after this turn ends; the desktop reconnects.

Verify the restart actually landed before calling the switch live: the gateway process start time must be newer than the switch, `hermes gateway status` must not say "pre-update code"/stale, and `hermes --version` must show the new commit. If it still reports stale, the restart did not happen.

Rolling back: repeat the two-step switch above with `stable` (`--set-channel stable`, then a plain `hermes update --yes`). Canary can write forward-incompatible state (the CLI warns) — back up first if state matters.

If the update dies in dependency resolution, don't assume network: `which git` must be the universal/arm64 build, because uv shells out to `git` to build git-sourced deps and an x86-only git shim on arm64 fails with `Bad CPU type`. See the PATH note under "Stuck or aborted `hermes update`" above.

### Update when the package index is unreachable (pypi.org)

Symptom: the update log ends in `Resolving Python dependencies failed` / `Installing Python dependencies failed` with TLS errors from `pypi.org` (`peer closed connection`, timeouts), and the next run refuses with `another update is already running ... a process it started still holds the checkout`.

The updater re-runs dependency resolution in a fresh environment and leaves a detached `hermes_cli/source_update` worker retrying after the parent exits — killing the parent is not enough.

1. Kill the worker, not just the parent:
```bash
pgrep -af "hermes_cli/source_update"   # one or more; kill each
```
2. Clear the stale install lock only after nothing holds it:
```bash
lsof ~/.hermes/installs/<install-key>/locks/install.lock   # must print nothing
rm -f ~/.hermes/installs/<install-key>/locks/install.lock
```
3. Retry through a reachable index — pypi.org is unreliable from this machine (TLS EOF/timeouts), the Tsinghua mirror is not:
```bash
UV_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple \
PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple \
hermes update
```
4. Verify by state: `hermes --version` shows the new sha with no warning, `hermes update --check` says `Up to date`, and `git -C ~/.hermes/hermes-agent rev-parse HEAD` equals the receipt's `post_update.sha`.

The desktop app updates separately through electron-updater (`app-update.yml` in the app bundle) and can sit one patch behind the CLI; when they disagree, compare `plutil -p "/Applications/Hermes Agent.app/Contents/Resources/install-stamp.json" | grep -E 'commit|displayVersion'` against `git -C ~/.hermes/hermes-agent rev-parse --short HEAD` and update whichever is behind.

### Multiple Hermes app bundles and desktop install cleanup

- **Identify the runtime bundle, not the name.** The real desktop app has bundle id `com.nousresearch.hermes-bundled` and ships `Contents/Resources/agent-payload`; `com.nousresearch.hermes.setup` is a v0.0.1 installer/launcher stub (tens of MB, icon + setup binary only) that holds no agent, skills, or memories. Check with `defaults read <app>/Contents/Info.plist | grep -E 'CFBundleIdentifier|CFBundleShortVersionString'` and `ls <app>/Contents/Resources/`.
- **Data lives outside the .app.** Config, skills, memories, and sessions are under `$HERMES_HOME` (~/.hermes); the Electron support dir is cache/cookies only. Removing an .app does not touch them — but check `System Events` login items and launch agents before deleting, and repoint or remove any login item still pointing at the old path, or login will silently fail to start the app.
- **Two update chains, two versions.** The CLI tracks git + `hermes update`; the desktop app tracks electron-updater. Compare the app's `install-stamp.json` commit/displayVersion against `git rev-parse HEAD` and `hermes --version`, and update whichever is behind — a current CLI does not mean a current desktop build.

