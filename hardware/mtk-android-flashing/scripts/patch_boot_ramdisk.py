#!/usr/bin/env python3
"""
MTK 设备 boot.img ramdisk 改造：把 ADB 三开关改对层级。

为什么需要它：ro.secure / ro.adb.secure / ro.debuggable / persist.sys.usb.config
的权威值在 boot.img 的 ramdisk 里（first-stage init 读取），ro.* 属性只设置一次，
改 /system/etc/prop.default 属于 second-stage、完全无效。

用法:
    python3 patch_boot_ramdisk.py boot_b.bin boot_b_patched.img
    python3 patch_boot_ramdisk.py boot_b.bin out.img --debuggable 1 --usb mtp,adb

策略：新 ramdisk 压缩后补零到原 ramdisk_size，boot.img 内部布局保持不变，
只需重算头部的 id（SHA1）。kernel/tags/second 一字节不动。
"""
import argparse
import gzip
import hashlib
import struct
import sys


def page_align(n, page):
    return (n + page - 1) // page * page


def parse_boot(d):
    assert d[:8] == b'ANDROID!', 'not an Android boot image (magic mismatch)'
    ks, ka, rs, ra, ss, sa, ta, ps = struct.unpack('<8I', d[8:40])
    hdr_ver = struct.unpack('<I', d[40:44])[0]
    k_off = ps
    r_off = k_off + page_align(ks, ps)
    s_off = r_off + page_align(rs, ps)
    return dict(ks=ks, rs=rs, ss=ss, ps=ps, hdr_ver=hdr_ver,
                k_off=k_off, r_off=r_off, s_off=s_off)


def read_cpio(cpio):
    entries, pos = [], 0
    while pos < len(cpio):
        if cpio[pos:pos+6] not in (b'070701', b'070702'):
            break
        if cpio[pos+6:pos+14] == b'TRAILER!':
            break
        hdr = cpio[pos:pos+110]
        f = lambda i: int(hdr[i:i+8], 16)
        fsize, namesize = f(54), f(94)
        name = cpio[pos+110:pos+110+namesize-1].decode('utf-8', 'replace')
        off = (pos + 110 + namesize + 3) & ~3
        entries.append(dict(ino=f(6), mode=f(14), uid=f(22), gid=f(30), nlink=f(38),
                            mtime=f(46), rdevmajor=f(78), rdevminor=f(86),
                            name=name, data=cpio[off:off+fsize]))
        pos = (off + fsize + 3) & ~3
    return entries


def build_cpio(entries):
    out = bytearray()
    for e in entries:
        nb = e['name'].encode() + b'\x00'
        out += b'070701'
        for v in (e['ino'], e['mode'], e['uid'], e['gid'], e['nlink'], e['mtime'],
                  len(e['data']), 0, 0, e['rdevmajor'], e['rdevminor'], len(nb), 0):
            out += b'%08X' % v
        out += nb
        while len(out) % 4:
            out += b'\x00'
        out += e['data']
        while len(out) % 4:
            out += b'\x00'
    tr = b'TRAILER!!!\x00'
    out += b'070701' + b'%08X' % 0 + b'%08X' % 0 + b'%08X' % 0 + b'%08X' % 0 + \
           b'%08X' % 1 + b'%08X' % 0 + b'%08X' % 0 + b'%08X' % 0 + b'%08X' % 0 + \
           b'%08X' % 0 + b'%08X' % 0 + b'%08X' % len(tr) + b'%08X' % 0 + tr
    while len(out) % 512:
        out += b'\x00'
    return bytes(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('dst')
    ap.add_argument('--debuggable', default='1', choices=['0', '1'])
    ap.add_argument('--secure', default='0', choices=['0', '1'], help='ro.secure / ro.adb.secure')
    ap.add_argument('--usb', default='mtp,adb', help='persist.sys.usb.config 目标值')
    a = ap.parse_args()

    d = bytearray(open(a.src, 'rb').read())
    h = parse_boot(bytes(d))
    print(f"kernel={h['ks']} ramdisk={h['rs']} second={h['ss']} page={h['ps']} hdr_v={h['hdr_ver']}")

    ramdisk = bytes(d[h['r_off']:h['r_off']+h['rs']])
    if ramdisk[:2] != b'\x1f\x8b':
        sys.exit('ramdisk 不是 gzip，这个脚本只处理 gzip+cpio(newc) 的 boot.img')
    entries = read_cpio(gzip.decompress(ramdisk))
    print(f"cpio 条目 {len(entries)}")

    target = next((e for e in entries if e['name'] == 'prop.default'), None)
    if target is None:
        sys.exit('ramdisk 里没有 prop.default —— 确认这不是 recovery 专用镜像或已改名')

    txt = target['data'].decode('utf-8', 'replace')
    before = txt
    rules = [
        ('ro.secure=1', f"ro.secure={a.secure}"),
        ('ro.secure=0', f"ro.secure={a.secure}"),
        ('ro.adb.secure=1', f"ro.adb.secure={a.secure}"),
        ('ro.adb.secure=0', f"ro.adb.secure={a.secure}"),
        ('ro.debuggable=0', f"ro.debuggable={a.debuggable}"),
        ('ro.debuggable=1', f"ro.debuggable={a.debuggable}"),
    ]
    for old, new in rules:
        txt = txt.replace(old, new)
    # persist.sys.usb.config 可能有 none / mtp 两行，全部统一（最后一行生效）
    import re
    txt = re.sub(r'^persist\.sys\.usb\.config=.*$', f'persist.sys.usb.config={a.usb}', txt, flags=re.M)
    if 'persist.service.adb.enable' not in txt:
        txt += '\npersist.service.adb.enable=1\n'
    else:
        txt = txt.replace('persist.service.adb.enable=0', 'persist.service.adb.enable=1')
    target['data'] = txt.encode('utf-8')
    print(f"prop.default {len(before)} -> {len(target['data'])} bytes")

    new_cpio = build_cpio(entries)
    new_rd = gzip.compress(new_cpio, 9)
    if len(new_rd) > h['rs']:
        sys.exit(f'新 ramdisk gzip {len(new_rd)} 超过原尺寸 {h["rs"]}：需要用 gzip -9 、'
                 f'减少改动，或改写头部并移动后续数据区')
    new_rd += b'\x00' * (h['rs'] - len(new_rd))

    d[h['r_off']:h['r_off']+h['rs']] = new_rd

    sha = hashlib.sha1()
    sha.update(bytes(d[h['k_off']:h['k_off']+h['ks']]))
    sha.update(struct.pack('<I', h['ks']))
    sha.update(new_rd)
    sha.update(struct.pack('<I', h['rs']))
    if h['ss']:
        sha.update(bytes(d[h['s_off']:h['s_off']+h['ss']]))
        sha.update(struct.pack('<I', h['ss']))
    digest = sha.digest()
    d[0x240:0x240+32] = digest + b'\x00' * (32 - len(digest))

    open(a.dst, 'wb').write(bytes(d))

    # ---- 自检 ----
    nd = open(a.dst, 'rb').read()
    orig = open(a.src, 'rb').read()
    k_ok = (hashlib.sha1(nd[h['k_off']:h['k_off']+h['ks']]).digest() ==
            hashlib.sha1(orig[h['k_off']:h['k_off']+h['ks']]).digest())
    chk = read_cpio(gzip.decompress(nd[h['r_off']:h['r_off']+h['rs']]))
    pd = next(e for e in chk if e['name'] == 'prop.default')['data'].decode('utf-8', 'replace')
    vals = {k: v for k, v in (l.split('=', 1) for l in pd.splitlines() if '=' in l)}
    print(f"\n✅ 已生成 {a.dst} ({len(nd)} bytes)")
    print(f"   kernel 未改动: {k_ok}")
    print(f"   ro.secure={vals.get('ro.secure')} ro.adb.secure={vals.get('ro.adb.secure')} "
          f"ro.debuggable={vals.get('ro.debuggable')}")
    print(f"   persist.sys.usb.config={vals.get('persist.sys.usb.config')}")
    if not k_ok:
        sys.exit('❌ kernel 被意外修改，不要刷这个镜像')


if __name__ == '__main__':
    main()
