---
name: mac-maintenance
description: "Mac例行维护 brew升级清repo倒垃圾。Use when 维护Mac开发环境清理空间"
triggers:
- Use when mac maintenance
trigger_type: general
---

# Mac Maintenance

Use when Peter asks for Mac cleanup, maintenance, or package/repo refresh.

## Run

1. Homebrew:

```bash
brew update && brew upgrade
```

2. Repos under `~/Projects`:

```bash
for repo in ~/Projects/*/.git; do
  dir=${repo:h}
  git -C "$dir" status --short --branch
  git -C "$dir" pull --ff-only
done
```

Skip dirty repos unless Peter explicitly asked to handle them. Report skipped paths.

3. Empty Trash:

```bash
osascript -e 'tell application "Finder" to empty trash'
```

4. Finish with terse counts:

- brew: upgraded / already current
- repos: pulled / skipped / failed
- trash: emptied / failed

## App bundles (duplicates & installer stubs)

When two similarly named apps exist, identify before deleting — a bundle is not
proof of a usable app.

- Classify each: a bundle id ending in `.setup` with version `0.0.1`, ~12 MB, and
  icon-only Resources is an installer stub; the real app has a product bundle id,
  a real version, and a large payload. See `references/app-bundle-cleanup.md`.
- Inventory what runs the bundle and what launches it (processes, login items,
  LaunchAgents). A login item pointing at the bundle you delete breaks the next
  login, not the app — repoint it to the survivor first.
- Find where the state actually lives before claiming removal is safe: app bundles
  hold little, data usually sits in `~/Library/Application Support/<bundle-id>`
  or the tool's own directory (e.g. `~/.hermes`). Record what exists and its size.
- Move to Trash (reversible), verify only the survivor remains and the running
  process is it, then empty Trash only on confirmation.
