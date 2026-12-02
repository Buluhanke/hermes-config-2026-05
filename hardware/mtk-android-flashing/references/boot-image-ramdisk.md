# boot.img 的 ramdisk：ADB 开关真正的所在地

改名层的顺序错了，后面所有工作都白做。**`ro.secure` / `ro.adb.secure` / `ro.debuggable` / `persist.sys.usb.config` 的权威值在 `boot.img` 的 ramdisk 里**，由 first-stage init 读取；`/system/etc/prop.default` 是 second-stage，`ro.*` 属性只允许设置一次，改它无效。改 system 分区能让人看得到文件内容真的变了（用精确回读能验证），但 ADB 依然连不上——这不是写入失败，是层级错了。

## 先看 boot 头与 cmdline

```python
import struct
d = open('boot_b.bin','rb').read(8192)
assert d[:8] == b'ANDROID!'
ks,ka,rs,ra,ss,sa,ta,ps = struct.unpack('<8I', d[8:40])
hdr_ver = struct.unpack('<I', d[40:44])[0]
print(ks, rs, ss, ps, hdr_ver)                     # kernel/ramdisk/second/page_size/header_version
print(d[0x40:0x40+512].split(b'\x00')[0].decode()) # cmdline（0x250 是错的偏移）
```

- `page_size` 常见 2048；数据区从 page 1（`offset = page_size`）开始，kernel 之后按 `page_size` 对齐接 ramdisk。
- cmdline 里没有 `slot_suffix` **不能**据此判断不是 A/B 运行（实测 X08A 的 `boot_a` / `boot_b` cmdline 完全相同，且都不带 slot_suffix；ramdisk 大小不同才说明是两个独立构建）。

## 解包 ramdisk（gzip + cpio newc）

```python
import gzip, struct
ko = ps                                    # kernel 起始
ro = ko + ((ks + ps - 1)//ps)*ps           # ramdisk 起始
ram = d[ro:ro+rs]
assert ram[:2] == b'\x1f\x8b'              # gzip
cpio = gzip.decompress(ram)                # magic b'070701' = newc
```

遍历 110 字节 ASCII 十六进制头：字段偏移 `ino@6 mode@14 uid@22 gid@30 nlink@38 mtime@46 fsize@54 namesize@94`，名字紧跟头部 `namesize-1` 字节，内容起点与长度都按 4 字节对齐。`TRAILER!!!` 结束。

## ramdisk 里要看的三样

| 文件 | 看什么 | 说明 |
|---|---|---|
| `prop.default` | `ro.secure` / `ro.adb.secure` / `ro.debuggable` / `persist.sys.usb.config` | **这才是真值**。出厂常为 `1/1/0` + `usb.config=none`、`usb.config=mtp` 两行并存（后者覆盖前者） |
| `default.prop` | 内容只有 `prop.default` 几个字 | 是符号链接，别当成空文件而跳过 |
| `init.rc` | `service adbd` 与 `on property:` 块 | 决定 ADB 到底会不会起来 |

`init.rc` 里 ADB 的启动条件通常是：

```text
service adbd /sbin/adbd --root_seclabel=u:r:su:s0
    disabled
    socket adbd stream 660 system system

# Always start adbd on userdebug and eng builds
on property:ro.debuggable=1
    write /sys/class/android_usb/android0/enable 1
    start adbd
```

**结论：只要 ramdisk 的 `prop.default` 里 `ro.debuggable=1`，adbd 自己就会起来，不需要新增 `service` 定义、不需要改 `init.rc`。** 看到 `--device_banner=recovery`、`service recovery`、只有 `recovery.fstab` 都属正常（MTK 常让 boot ramdisk 兼带 recovery 角色），不代表刷错了镜像。

## 改与重打包（保持原尺寸，省布局风险，但不省校验风险）

1. 只改 `prop.default` 的文本值：
   - `ro.secure=0`、`ro.adb.secure=0`、`ro.debuggable=1`
   - 所有 `persist.sys.usb.config=...` 行统一改成 `mtp,adb`（重复 key 以最后一条生效，但别留 `mtp,adb,adb` 这种拼接残留）
   - 补 `persist.service.adb.enable=1`
2. 按原顺序重打 cpio（保留每个条目的 ino/mode/uid/gid/nlink/mtime），尾部 512 字节对齐。
3. `gzip.compress(cpio, 9)`，**若比原 `ramdisk_size` 小就补 `0x00` 到原尺寸**——这样 `boot.img` 里 kernel/ramdisk/recovery_dtbo/dtb 的相对布局完全不变，不用动头部偏移字段。
4. 重算头部 0x240 处的 id（SHA1，顺序：`kernel` + `kernel_size(LE4)` + `ramdisk` + `ramdisk_size(LE4)` + `second` + `second_size(LE4)`），补零到 32 字节。
5. `mtk w boot_b boot_b_patched.img`——boot 分区通常只有 16~32MB，**一次写入 20 秒**，比刷 2GB system 便宜两个数量级。

> ⚠️ **实测结论：手工重打包的 boot 会被 bootloader 拒收。** 把 `prop.default` 改对、kernel 未动、尺寸不变、头部 id 重算 —— 全套自检全绿，刷入后仍然白屏 + 屏幕左侧数行英文 + 无限重启。boot 镜像的校验不止头部那个 id（还牵涉 AVB / verity key / 平台签名），**手工重打包不能假定可启动**。
>
> 因此把刷 boot 当成一次需要救援预案的操作：原始 `boot_X.bin` 已在本地且 SHA256 已校验、能再进 BROM，才允许刷改造版；刷完不开机就**立刻刷回原厂 boot**（同样 20 秒），不要重试改造版。
>
> 救砖时 preloader 窗口极短，直接开 mtk 会 `Handshake failed after retries` —— 让用户按住音量+ **并且一直不松**再上电，设备才会停在 BROM。

现成脚本：`scripts/patch_boot_ramdisk.py`（解析 → 改 prop → 重打包 → 重算 id，一条命令出镜像）。

## 三项自检（第三项是能不能救回来）

```python
# 1) kernel 必须逐字节没动
hashlib.sha1(new_d[ko:ko+ks]).hexdigest() == hashlib.sha1(old_d[ko:ko+ks]).hexdigest()
# 2) 新 ramdisk 解出来的 prop.default 值正确、ramdisk_size 与原值相同
```

再 `file` 一下产物仍是 `Android bootimg` 大小等于原分区镜像（如 16777216），才算可刷。

**前两项全绿也只说明"改对了"，不说明"能启动"。** 第三项自检才是决定性的：原厂 boot 备份在不在手边、BROM 还能不能进、刷回的命令准备好了没有。这三个问题有任何一个答不上来，就先别刷 boot。

## 顺序建议

boot 分区小、刷得快、且是 ADB 的唯一开关——**先刷 boot 打通 ADB，再做 system 分区的大改造**。ADB 一旦通了，后续 `adb reboot` / `adb shell` / `adb push` 全部可用，不再需要用户每次按音量键进 BROM，能省掉整轮轮询式的拔插协作。
