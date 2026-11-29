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
5. 以上全空/关闭 → 结论是链路或 SIM 套餐限速（运营商侧），设备端无解。换卡/换运营商/改善信号才是方向。不要为了「解限速」去刷机。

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
