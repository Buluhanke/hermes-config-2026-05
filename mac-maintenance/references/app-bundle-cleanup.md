---
name: app-bundle-cleanup
description: 识别并清理 macOS 重名/重复 app 包，区分安装向导占位与真实客户端，重指登录项后安全删除。
version: 1.0.0
author: aimac
license: MIT
metadata:
  hermes:
    tags: [macos, cleanup, apps, launchd, login-items]
    related_skills: [mac-maintenance]
---

# App bundle cleanup on macOS — identify, then remove

## When to Use

Two similarly named apps exist (or an app plus an installer stub) and the user wants
the duplicate gone. The rule that matters: a bundle is not proof of a usable app,
and a clean removal has to survive the next login.

## 1. Inventory

```bash
ls -d /Applications/*.app ~/Applications/*.app 2>/dev/null | grep -i <keyword>
find /Applications ~/Applications -maxdepth 3 -iname '*<keyword>*.app' 2>/dev/null
```

Also check `~/Desktop` — users keep apps there and it is easy to miss.

## 2. Classify before touching anything

```bash
defaults read "/Applications/X.app/Contents/Info.plist" \
  | grep -E 'CFBundleIdentifier|CFBundleShortVersionString|CFBundleExecutable'
du -sh "/Applications/X.app"
ls "/Applications/X.app/Contents/Resources" | head -20
```

| Signal | Installer / setup stub | Real app |
|---|---|---|
| Bundle id | ends in `.setup` | stable product id, e.g. `com.vendor.product` |
| Version | `0.0.1` | real semver |
| Size | ~10–20 MB | hundreds of MB or GB |
| Resources | icon only | payload: app bundle, runtime, frameworks |
| Executable | installer/launcher binary | app executable + helper processes |

A stub can still be a legitimate login item (it may be what opens or installs the
real app), so check what it does before deleting it.

## 3. What runs it and what launches it

```bash
ps aux | grep -F "/Applications/X.app/Contents/MacOS" | grep -v grep
launchctl list | grep -i <keyword>
osascript -e 'tell application "System Events" to get name of every login item'
osascript -e 'tell application "System Events" to get path of login item "<item name>"'
```

The main way a clean removal breaks the next boot is a login item or LaunchAgent
still pointing at the bundle you delete.

## 4. Find where the data actually is

App bundles usually hold no user data. State lives in
`~/Library/Application Support/<bundle-id>`, `~/Library/Preferences/<bundle-id>.plist`,
`~/Library/Caches`, or the tool's own directory (e.g. `~/.hermes`).

Record what exists before removal, so "did I delete my data?" can be answered
with evidence rather than assurance:

```bash
ls -d ~/Library/Application\ Support/*<keyword>* ~/Library/Preferences/*<keyword>* 2>/dev/null
```

## 5. Repoint, then remove

1. Delete the old login item and add a new one pointing at the surviving bundle
   (`osascript` + System Events), so the next login launches the real app.
2. Check for LaunchAgents referencing the old path:
   `grep -l "/Applications/Old.app" ~/Library/LaunchAgents/*.plist` — update or
   remove them; a stale path fails silently at login.
3. Move the old bundle to Trash:
   `osascript -e 'tell application "Finder" to delete POSIX file "/Applications/Old.app"'`
4. Verify: only the survivor remains in `/Applications`, the running process is the
   survivor, and the login item resolves to the survivor.
5. Empty Trash only after the user confirms — Trash is the undo window.

## Pitfalls

- Never delete by name alone: two bundles can differ by bundle id, version, and
  payload, and one is often a stub.
- Deleting a bundle while a login item or LaunchAgent points at it leaves a broken
  autostart, not a broken app.
- Don't claim "data untouched" from the app bundle alone — verify the real data
  directory and its contents.
- If the stub is what launches the real app at login, deleting it changes
  autostart behaviour even though it looks disposable.
