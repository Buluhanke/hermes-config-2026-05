# Stuck / Hung GUI Updater — full diagnostic + fix (kk, 2026-07-17)

## Symptom
Desktop app "一直没成功" updating. App window gone, no chat. Relaunch doesn't help.
The failure is the **updater itself freezing**, not the app or your model/creds.

## Reproduction recipe (what I saw)
1. App self-triggers update (user clicked "Check for Updates" / update overlay).
   `apps/desktop/electron/main.ts` `applyUpdates()` spawns:
   ```
   ~/.hermes/hermes-setup --update --branch main \
     --target-app ~/.hermes/hermes-agent/apps/desktop/release/mac-arm64/Hermes.app
   ```
   ...then quits after a dwell to release the venv shim. Updater is supposed to
   rebuild + relaunch the app when done.
2. Updater is a **Cocoa GUI binary**. It entered its run loop and never advanced.
   Observed 40+ minutes later:
   - `%CPU = 0.0`, `STAT = Ss`
   - `pgrep -P <PID>` → no children
   - `lsof -p <PID>` → no TCP/network connections, no tty
   - `sample <PID> 3` → entire stack is `NSApplication run → nextEventMatchingMask → _DPSBlockUntilNextEventMatchingListInMode → mach_msg` (idle event loop)
3. `.hermes-update-in-progress` held `<PID>\n<epoch>` — looks "in progress" but PID is dead.
4. Watchdog `hermes-desktop-watchdog` (job 2965c4f50530) skips relaunch while the
   marker exists → permanent stuck state until manual intervention.

## Confirm it's the same bug (copy-paste)
```bash
ps -o pid,etime,%cpu,stat,command -p "$(head -1 ~/.hermes/.hermes-update-in-progress)" 2>/dev/null
pgrep -P "$(head -1 ~/.hermes/.hermes-update-in-progress)"
lsof -nP -p "$(head -1 ~/.hermes/.hermes-update-in-progress)" 2>/dev/null | grep -iE 'TCP|ESTABLISHED'
pgrep -f "mac-arm64/Hermes.app" >/dev/null && echo UP || echo DOWN
```

## Fix
```bash
PID=$(head -1 ~/.hermes/.hermes-update-in-progress)
kill -9 "$PID"
rm -f ~/.hermes/.hermes-update-in-progress
open ~/.hermes/hermes-agent/apps/desktop/release/mac-arm64/Hermes.app
sleep 8
pgrep -f "hermes-setup --update" >/dev/null && echo "WARN respawned" || echo "OK no updater"
tail -6 ~/.hermes/logs/desktop.log   # expect: "Hermes backend is ready. Finalizing desktop startup"
```

## Was a real update needed?
Usually no. Check before assuming a rebuild:
```bash
git -C ~/.hermes/hermes-agent status -sb
git -C ~/.hermes/hermes-agent log -1 --format="%h %ci %s"
cat ~/.hermes/desktop-build-stamp.json
ls -lT ~/.hermes/hermes-agent/apps/desktop/release/mac-arm64/Hermes.app
```
If checkout == origin/main and bundle mtime/contentHash are sane → just relaunch.

## Notes
- Update is user-triggered only (IPC `hermes:updates:apply`, menu `checkForUpdatesItem`).
  No auto-update-on-startup, so relaunching won't re-trigger the loop.
- To perform a real update without the fragile GUI path: `hermes update` (CLI).
- `sample` tool: /usr/bin/sample, usage `sample <pid> <seconds> -mayDie`.

## 2026-12-15 追加：CLI `hermes update` 成功后仍报 "6 attempts / unfinished"

CLI 更新本身可能已成功（git HEAD 到最新、`/health` 版本匹配、receipt exit_code 0），
但提示条仍会刷 "6 attempts / unfinished"——这不是更新失败，原因有两层：

1. **残留记账**：`~/.hermes/installs/<hash>/source-completion-pending` 与
   `source-completion-attempts`（值 6 = 已达上限）没清。删掉等于假装完成，属未完成状态；
   正确做法是让下一次真正的 build 跟进跑通后再看是否清掉。
2. **build 跟进失败（真根因）**：仓库固定要 **pnpm 12.15.0 + Node 26**
   （`pm/lock.json`），系统常见 pnpm 11.x / Node 22 会给出
   `ERR_PNPM_UNSUPPORTED_ENGINE`，工作区依赖装不全（`apps/desktop/node_modules` 只有几十项、
   `@nous-research/ui/dist` 只有 1 个文件），web 构建随后报 `TS2307` 找不到
   `@nous-research/ui/...`。表现是 "update 失败"，实际是依赖没装全。

```bash
# 确认卡住点
ls ~/.hermes/installs/*/source-completion-* 2>/dev/null
cd ~/.hermes/hermes-agent && pnpm -v && node -v        # 要 12.15.0 / v26.x

# 用对的 toolchain 补依赖（约 2 分钟），然后重建 web
node 26.12.1 + pnpm 12.15.0 下执行 pnpm install --frozen-lockfile
node scripts/build-webapp.mjs            # expect rc 0，产出 hermes_cli/web_dist/index.html
```

- 桌面端（electron）运行时另需 `apps/desktop/node_modules/electron/dist`，更新不一定会补；
  缺了就 `hermes uninstall --gui`，不用桌面端的话更新不会再要求构建它。
- 命令被 flagged（"script execution via -e/-c" / heredoc）时用户已存 'always' 批准，直接执行即可。
