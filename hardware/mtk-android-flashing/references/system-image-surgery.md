# 分区镜像改造：dump 之后怎么改再刷回去

拿到全量备份 + BROM 写权限后，比刷别人的包更可控的路子是：改本机 `system` 镜像 → 写回 → 验证。本文只讲镜像层操作；抓 BROM、备份、写入命令见 SKILL.md 与 `toolchain.md`。

## macOS 上读写 ext4：e2fsprogs 的 debugfs

macOS 原生不认 ext4，也不必去装 fuse —— `debugfs` 直接操作镜像文件，不需要挂载，还支持写入。

```bash
brew install e2fsprogs
export PATH="/opt/homebrew/opt/e2fsprogs/sbin:$PATH"

file system_a.bin                      # Linux rev 1.0 ext2 filesystem ... (extents) (large files)
dumpe2fs -h system_a.bin | grep -E 'Block count|Block size|Filesystem features'

debugfs -R "ls -l /"            system_a.bin      # 列目录
debugfs -R "ls /system/app"     system_a.bin
debugfs -R "cat /system/etc/prop.default" system_a.bin
debugfs -R "stat /system/bin/adbd" system_a.bin    # 确认文件存在与大小
debugfs -w system_a_patched.bin                     # 写入模式（rm / write / mkdir）
```

- sudo 备份出来的 `.bin` 属 root，普通用户可读——够读够写副本，但用 `cp` 出来的副本要先 `chown` 到自己再改。
- **永远在副本上改**：`cp system_a.bin system_a_patched.bin`，dump 原件留档。改动可逆的前提就是原件没动过。

### debugfs 写回的三件事（不写就会踩）

1. **改现有文件 = 先 dump 出来、改本地副本、`rm` 掉原文件、再 `write` 回去**——debugfs 没有直接编辑文件内容的命令：

```bash
debugfs -R "dump /system/etc/prop.default /tmp/prop.orig" img
debugfs -w -R "rm /system/etc/prop.default" img
debugfs -w -R "write /tmp/prop.fixed /system/etc/prop.default" img
```

2. **`write` 之后一定要用 `sif` 修回属主与权限**，否则文件落到镜像里是当前用户的 uid/gid，init 可能拒绝加载：

```bash
debugfs -w -R "sif /system/etc/init/adbd.rc mode 0100644" img
debugfs -w -R "sif /system/etc/init/adbd.rc uid 0" img
debugfs -w -R "sif /system/etc/init/adbd.rc gid 0" img
debugfs -R "stat /system/etc/init/adbd.rc" img     # 复核 Inode 与 Mode
```

3. **debugfs 没有 `rm -r`**，删目录要自己递归：`ls -p <dir>` 输出形如 `/inode/mode/uid/gid/name/size/`，按 `/` 切开取 `parts[1]=inode, parts[2]=mode, parts[5]=name`，`mode` 转八进制后 `& 0o170000 == 0o40000` 判目录，先递归清子项再 `rmdir`。现成实现：`scripts/debugfs_rmrf.py`。
4. **改完必须 `e2fsck -fy <img>` 收尾**（sudo 目录里直接写会留下不一致），跑两遍都不报错才算干净：第二遍输出应该没有“文件系统已被修改”以外的修整动作。

### 读 boot 分区 cmdline（verity / androidboot 参数）

boot image 头是 `ANDROID!`，cmdline 在 **0x40**（512 字节），`extra_cmdline` 在 **0x260**（1024 字节）；网上常见的 0x250 是错的偏移，会读出乱码。

```python
d = open('boot_a.bin','rb').read(8192)
print(d[0:8])                                            # b'ANDROID!'
print(d[0x40:0x40+512].split(b'\x00')[0].decode())       # cmdline
print(d[0x260:0x260+1024].split(b'\x00')[0].decode())    # extra_cmdline
```

看到 `veritykeyid=id:...` 只说明预留了 verity key，不代表启用；配合下面这条判。

### verity 到底开没开：看 metadata 分区

fstab 里 `verify=/dev/block/platform/.../by-name/metadata` 写成什么样都不能单独下结论（厂商常挂个 `recoveryonly` 标记）。决定性判据：

```bash
file metadata.bin                       # “data” 而非 ext4 → 不是文件系统
xxd metadata.bin | head                 # 全 0x00 = hashtree 没生成 = 启动不校验
```

**metadata 全零 ⇒ dm-verity 未启用，改 system 不会触发校验失败。** 有大量非零数据才需要连同 vendor 的 fstab/boot cmdline 一起处理。

## 动手前必查的 5 项事实

每台设备结构都可能不同，这 5 项决定「能不能改、怎么改」，一次 `debugfs -R cat` 就够，别猜：

| # | 查什么 | 在哪看 | 含义 |
|---|---|---|---|
| 1 | `ro.secure` / `ro.adb.secure` / `ro.debuggable` | `/system/etc/prop.default` | Android 的 ADB 三开关，出厂通常是 `1/1/0` |
| 2 | 有没有 `adbd.rc` | `ls /system/etc/init` | 缺它 = 没人启动 adbd |
| 3 | 有没有 `service adbd` | `grep '^service' /init.rc` | 只有 ueventd/console 之类说明 adbd 被摘了 |
| 4 | `/system/bin/adbd` 在不在 | `stat /system/bin/adbd` | 在 = 只需补 service，不用移植二进制 |
| 5 | `ro.boot.selinux` | `/system/build.prop` | `disable` = 没有 SELinux 策略墙要处理 |

另看一眼 `init.usb.configfs.rc`：里面若还有 `on property:sys.usb.config=adb … start adbd`，说明触发链路是好的，缺的只是服务定义。

## 恢复 ADB

> ⚠️ **先确认层级，否则后面全白做**：`ro.secure` / `ro.adb.secure` / `ro.debuggable` / `persist.sys.usb.config` 的权威值在 **`boot.img` 的 ramdisk 里**（first-stage init 读取），而 `ro.*` 属性只允许设置一次。改 `/system/etc/prop.default` 属于 second-stage，**写了也不生效**。症状极有迷惑性：精确回读能证明 system 分区里内容真的变成了 `1`，ADB 却连不上。先解包 boot 分区看 ramdisk 里的 `prop.default`（见 `boot-image-ramdisk.md`）；boot 那份写着 `ro.debuggable=0` 时，下面这套改 system 的做法不会生效。同理 `service adbd` 可能指向 ramdisk 里的 `/sbin/adbd`，补 `/system/bin/adbd` 没意义。

在 boot 那份已经放开、或你确认本机型确实由 system 层补位之后，再看下面三件套：

1. **改开关** —— `/system/etc/prop.default`：`ro.secure=0`、`ro.adb.secure=0`、`ro.debuggable=1`，并追加 `persist.service.adb.enable=1`、`persist.sys.usb.config=mtp,adb`。
2. **补服务定义** —— 新建 `/system/etc/init/adbd.rc`：

```text
service adbd /system/bin/adbd
    class core
    socket adbd seqpacket 660 system system
    disabled
```

`seclabel u:r:adbd:s0` 一行在 `ro.boot.selinux=disable` 的机型上没必要加；enforcing 的机型才需要，且要确认策略里有 adbd 域。

3. **触发 USB 配置** —— 靠 `init.usb.configfs.rc` 已有的规则，把 `sys.usb.config` 置成 `mtp,adb`（上面 prop 里那条 `persist.*` 就是干这个的）。

> 只做第 1 步没用：`start adbd` 找不到服务会静默失败。第 1 步和第 2 步必须成对做。

## 删预装

- 可删：`/system/app/` 下的视频/音乐/商店/快应用/语音助手/屏保/反馈上报/儿童生态/推送 SDK 这类用户级应用。
- **别删** `/system/priv-app/` 的骨架：`PackageInstaller`、SystemUI、设置(`*Settings`)、`StorageManager`、`ManagedProvisioning`、`DefaultContainerService`、`ExternalStorageProvider` —— 删了黑屏或装不了 APP。
- 删目录用 `debugfs -w -R "rmdir /system/app/<名>"` 前先 `ls` 确认里面只有该应用；大目录先 `rm` 文件再 `rmdir`。
- 厂商的「工程模式」「备用桌面(FallbackHome)」保留：前者是救砖入口，后者是换桌面失败时的兜底。

## 关 OTA（三条通道，堵一条不够）

小爱系固件本质是 OpenWrt 改的，升级触发点分散：

| 通道 | 位置 | 堵法 |
|---|---|---|
| 定时任务 | `/bin/ota` 的 `download_upgrade()` 与 `upgrade()` | 函数体开头 `return 1` |
| 收到升级包 | `/bin/flash.sh` 的 `upgrade_param_check()` | 函数体开头 `return 1` |
| 联网/配网 | `/etc/init.d/wireless` 里的升级下载段 | 改成打印 `download_fail` 后 `exit 3` |
| 客户端 | `/system/priv-app/` 里的 OTA 更新应用 | 整个目录删掉 |

`/bin/ota` 可能不在 system 分区——system 里 `stat` 查不到就去 **vendor 分区**里找，别因为查空就以为没有 OTA。

**A/B 双槽是「刷了又被覆盖」的真凶**：OTA 不会改你刷的 `system_a`，而是往 `system_b` 写官方新版再切启动槽，看起来就像你的改动被抹掉了。所以关 OTA 之外，还要确认启动槽指向你刷的那一槽。

## 写回与验证顺序

1. `mtk w system_a system_a_patched.bin` 写回，之前已备份原镜像。
2. 断电重启，等 1~2 分钟。
3. 先验 `adb devices` 出设备（授权提示要在设备屏上点允许），再谈装 APP。
4. 没起来：先切回原厂槽（`boot_b`/`system_b`）确认机器没砖，再回头查改动——十有八九是删了 priv-app 里的骨架应用。

> 读镜像、改 prop、补 service 的依据都来自实测镜像结构；**首次写入前在自己那一型的副本上验证一遍**，别拿唯一备份做试验。
