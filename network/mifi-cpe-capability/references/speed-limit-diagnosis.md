# CPE / 随身WiFi 网速限制排查

## 判定顺序（不可颠倒）

1. **同路径对照测速**：用 `curl --interface <USB网卡IP>` 测设备出口，再用同一目标测另一条出口。两者都慢 = 链路/对端瓶颈，不是设备限速。跨境站（Cloudflare 等）天然慢，不能作为限速证据。
2. **枚举本地限速开关**（ZTE Web 后台，从 `js/service.js` 提取真实字段名，不要猜 cmd 名）：
   - 流量限额：`flux_data_volume_limit_switch`（0=关闭）、`flux_data_volume_limit_unit`、`flux_data_volume_limit_size`、`flux_limited_disconnect`
   - WiFi 按 MAC 限速：`wifi_speed_control_enable`、`wifi_speed_high_mac_list`、`wifi_speed_low_mac_list`
   - 省电/带宽限速：`router_bw_switch`，对应 `getPowerSavingMode`(cmd) / `setPowerSaving`(goformId=`SPEED_LIMIT_POWER_SAVE_SET`)
   - 单设备限速：`SPEED_CONTROL_ADD` / `SPEED_CONTROL_DELETE`（参数 option/mac/ip_addr/upload_speed/download_speed）
   - 流量统计：`userflowEnable` / `userflowCount`、`USER_FLOW_STATISTIC_SET`
   - 读法：`/goform/goform_get_cmd_process?cmd=<字段列表>&multi_data=1`
3. **查远程管理/云控标志**（`js/config/config.js`）：`IS_SUPPORT_REMOTE`、`REMOTE_MANAGEMENT_SUPPORT`、`HAS_TR069`。全为 false 说明固件不支持远程管理 → 不存在云控限速，别去刷去控固件。
4. **网络锁**：`mc_unlock_nck_time`（网络解锁次数），`UNLOCK_NETWORK` 需要 unlock code；次数为 0 通常表示无锁网，不必解。
5. **查 WiFi 工作频段**：见下节。RedCap 设备硬件双频但固件常默认只开 2.4GHz；2.4G 拥堵下吞吐只有十几 Mbps，是「同卡手机快、CPE 慢」的常见设备侧原因。
6. 以上全空/关闭且频段已最优 → 结论是链路或 SIM 套餐限速（运营商侧），设备端无解。换卡/换运营商/改善信号才是方向。不要为了「解限速」去刷机。

## WiFi 频段：同卡手机快 / CPE 慢的头号设备侧原因

- 读 `js/config/config.js` 的 `WIFI_HAS_5G`：`!0`（false）表示 UI 层隐藏 5GHz 入口；硬件仍可能双频。例：中兴 F40 / MU3650 用 8800D40L，2.4G 与 5G 各 286Mbps，但不能同时开，必须二选一。
- 主 SSID 页 `#wifi_main_ssid` 有三个 radio：`wifi_switch_24G_disable`(chip1)、`wifi_switch_5G_enable`(chip2)、`wifi_switch_all_disable`(0)。切 5G = 真实点击 5G radio → 点「应用」，用 CDP `Input.dispatchMouseEvent` + `Input.insertText`，JS 改 `input.value` 不触发 Knockout 绑定。
- **UI 选中不等于生效**：点应用返回 `{"result":"success"}`、页面变成「5GHz基本设置」都不能证明频段已切。必须读回 `WiFiModuleSwitch`（1=2.4G、2=5G）与 `wifi_5g_enable`；该值会因地区码/DFS 限制或已有 WiFi 客户端连接而回滚到 2.4G，所以切换前先让客户端断开、并核对地区码。
- 频段选择是设备侧配置而非限速开关；读回无效就恢复原选择，不把半吊子状态留在设备上。

## 频段锁（可逆调优，非提速捷径）

开发者选项里有 NR/LTE 频段勾选（如 `nr5gSaBand41`、`nr5gSaBand78`）和多个「应用」按钮，NR 区是 y 最大的那个。改完必须：
- 读回 `nr_band` / `network_type` 确认实际生效；
- 无效则恢复原勾选并再次应用，不把半吊子设置留在设备上。

设备仍报告原频段说明该 SIM/区域不支持目标频段或设置未生效，不是提速机会。

## 操作注意

- service 方法调用需有效 session；页面无登录框不等于 session 有效，set 命令返回 `Login Fail` 就先重新登录再试。
- 回调先存 `window.__x` 再读，不要用 Promise 包（callback 不触发会永久挂住）。
- 登录态单 tab：`Page.reload` 或另开 tab 会丢 session，登录与后续操作放同一脚本连续做完。
- set 命令被拒（UnknownError）就停，不要反复重试同一参数。
