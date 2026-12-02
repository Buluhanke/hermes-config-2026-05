# 工具链获取与校验

## mtkclient（MTK 线刷主力，macOS/Linux 可跑）

**不在 PyPI**：`uv pip install mtkclient` 会直接报 `not found in the package registry`。取源码：

```bash
mkdir -p ~/.hermes/tools && cd ~/.hermes/tools
uv venv mtk-venv --python 3.11 && source mtk-venv/bin/activate

# 首选 git（archive zip 容易被超时截断）
git clone --depth 1 https://github.com/bkerler/mtkclient.git
cd mtkclient && uv pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
```

git 不可用时退化到归档包，但必须走镜像 + 后台长超时 + 验完整性：

```bash
curl -sL --max-time 1500 -o mtk.zip \
  "https://gh-proxy.com/https://github.com/bkerler/mtkclient/archive/refs/heads/main.zip"
unzip -tq mtk.zip && echo OK      # 报 End-of-central-directory = 半截包，重下
```

依赖自检：`python -c "import usb, serial, Crypto; print('deps ok')"`。macOS 需要 libusb（`brew install libusb`）。

常用命令（连上设备后）：

```bash
python mtk printgpt                 # 看分区布局，先确认再动手
python mtk r boot_a,boot_b,system_a,system_b,userdata backup.bin  # 备份
python mtk w system_a system_a.img  # 写单一分区
python mtk reset                    # 写完复位
```

GUI 版 `mtk_gui` 需要 PySide6；CLI 足够，且 GUI 偶发连不上、闪退，排障时用 CLI 更可控。

## payload_dumper（拆官方 payload.bin）

```bash
cd ~/.hermes/tools
curl -sL --max-time 120 -o pd.zip "https://codeload.github.com/vm03/payload_dumper/zip/refs/heads/master"
unzip -tq pd.zip && unzip -oq pd.zip
cd payload_dumper-master && pip3 install -r requirements.txt
python payload_dumper.py payload_xxx.bin      # 输出到 output/
```

解出来是分区 img（部分要改扩展名成 .bin 再喂给 mtkclient）。原 repo 声明适配 py3.8；用更新的 Python 时装依赖冲突就退回 3.8/3.11 单独 venv。

## Amlogic 系（OH2P / LX06 / L06A）另一套

不用 mtkclient：Amlogic Flash Tool（`update.exe`）+ squashfs 固件。

```bash
./update.exe identify                       # 拔插电源后立刻执行，抢烧录窗口
./update.exe bulkcmd "setenv boot_part boot0"
./update.exe bulkcmd "saveenv"
./update.exe partition system0 root_patched.squashfs
```

Linux 原生方案有社区套件（免 Windows 驱动），macOS 上驱动与识别问题较多，Amlogic 系优先用 Windows 或社区 Linux 脚本。
