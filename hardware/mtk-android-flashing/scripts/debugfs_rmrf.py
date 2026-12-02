#!/usr/bin/env python3
"""debugfs 递归删除 / 批量 rm 工具 —— 补 debugfs 没有 `rm -r` 的缺口。

用法：
    python3 debugfs_rmrf.py <镜像> rm /system/app/Youku [/system/app/TxVideo ...]
    python3 debugfs_rmrf.py <镜像> ls /system/app
    python3 debugfs_rmrf.py <镜像> stat /system/etc/init/adbd.rc
    python3 debugfs_rmrf.py <镜像> fixperm /system/etc/init/adbd.rc 0100644 0 0

要点：
  * 只改副本，原镜像不动。
  * 删完 / 改完记得 e2fsck -fy <镜像>。
  * debugfs 路径不同时设环境变量 DEBUGFS。
"""
import os
import subprocess
import sys

DEBUGFS = os.environ.get("DEBUGFS", "/opt/homebrew/opt/e2fsprogs/sbin/debugfs")


def run(img, cmd):
    r = subprocess.run([DEBUGFS, "-w", "-R", cmd, img],
                       capture_output=True, text=True, timeout=600)
    return (r.stdout or "") + (r.stderr or "")


def ls_p(img, path):
    """debugfs `ls -p` → [(inode, mode_octal, name)]，跳过 . 和 .."""
    out = []
    for line in run(img, f"ls -p {path}").splitlines():
        line = line.strip()
        if not line.startswith("/"):
            continue
        parts = line.split("/")
        # '/inode/mode/uid/gid/name/size/'
        if len(parts) < 7:
            continue
        inode, mode, uid, gid, name = parts[1], parts[2], parts[3], parts[4], parts[5]
        if name in (".", "..") or not name:
            continue
        out.append((inode, mode, name))
    return out


def is_dir(mode):
    try:
        return (int(mode, 8) & 0o170000) == 0o40000
    except ValueError:
        return False


def exists(img, path):
    return "Inode" in run(img, f"stat {path}")


def rmrf(img, path):
    if not exists(img, path):
        print(f"  skip (不存在) {path}")
        return False
    for inode, mode, name in ls_p(img, path):
        full = path.rstrip("/") + "/" + name
        if is_dir(mode):
            rmrf(img, full)
        else:
            run(img, f"rm {full}")
    run(img, f"rmdir {path}")
    ok = not exists(img, path)
    print(f"  {'✅ 已删' if ok else '❌ 失败'} {path}")
    return ok


def fixperm(img, path, mode, uid, gid):
    for field, val in (("mode", mode), ("uid", uid), ("gid", gid)):
        run(img, f"sif {path} {field} {val}")
    print(run(img, f"stat {path}")[:400])


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    img, action, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    if not os.path.exists(img):
        sys.exit(f"镜像不存在: {img}")

    if action == "rm":
        for p in args:
            rmrf(img, p)
        print("\n记得跑: e2fsck -fy " + img)
    elif action == "ls":
        for p in args:
            for inode, mode, name in ls_p(img, p):
                print(f"  {inode:>8} {mode} {'d' if is_dir(mode) else '-'} {name}")
    elif action == "stat":
        for p in args:
            print(run(img, f"stat {p}"))
    elif action == "fixperm":
        if len(args) < 4:
            sys.exit("用法: fixperm <路径> <mode如0100644> <uid> <gid>")
        fixperm(img, args[0], args[1], args[2], args[3])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
