# 型号速查：数据口 / 固件 / ADB 现状

判断顺序：先看机身底部标签的**型号**，再决定是否需要拆机。型号不对，后面全白做。

| 型号 | 产品 | SoC | 数据口位置 | 备注 |
|---|---|---|---|---|
| X08A | 小米小爱触屏音箱 Pro 8（8 寸屏，1280×800） | MT8167A + 1G/8G，Android 9 | **拆机**：撕底部防滑胶垫 → 拧螺丝 → 底盖内小板上的 Micro-USB | 外壳 DC 12V 圆口仅供电 |
| X08C / X08E | Redmi 触屏音箱 8 系 | MTK | 同上（底盖内） | 常与 X08A 混称，固件**不通用** |
| OH2P | Xiaomi 智能音箱 Pro（新款圆柱） | Amlogic A113X | 底部**外露 Type-C**，不用拆 | 走 Amlogic Flash Tool / update.exe，不是 mtkclient |
| LX06 | 小爱音箱 Pro（旧款黑色带红外） | Amlogic A113X | 拆机后主板上的 Micro-USB | 社区补丁最成熟（open-xiaoai） |
| L06A | 小米 Sound 高保真音箱 | Amlogic A113X | 拆机后主板 Micro-USB | 同上 |

## SoC 决定工具链，别搞错

- **MTK（MT8167A 等）** → `mtkclient` / SP Flash Tool，BROM 模式，VID 0x0e8d。
- **Amlogic（A113X 等）** → Amlogic Flash Tool + `update.exe identify / bulkcmd / partition system0 <img>`；分区是 boot0/boot1 + system0/system1 + data 的 NAND 双槽，固件是 squashfs。

## 固件与 ADB 现实

- 官方**稳定版固件不给 ADB、不给开发者选项**；要装第三方 APP/桌面，必须刷开发版或测试版固件。
- 拿不准版本：先在设备设置里看当前固件号，或抓 OTA 接口 / 用社区固件查询站取同版本包。跨大版本直接写分区风险高。
- Amlogic 系有社区补丁固件（开 SSH、关 OTA），默认密码通常是 `open-xiaoai` 一类公开值；**优先用与设备当前版本号一致的包**。
- 小米固件 CDN 形如 `https://cdn.cnbj1.fds.api.mi-img.com/xiaoqiang/rom/<型号>/payload_<版本>_<哈希>.bin`，哈希随版本变，必须从 OTA 接口或社区帖拿到完整链接，不能猜。

## 刷完能做什么

ADB 通了之后才是改造阶段：装第三方桌面（如触屏音箱的 HomeView 类）、换启动器、装影音/HA 客户端。带屏机型存储普遍只有 8G，装大 APP 前先看剩余空间。
