# WARP MASQUE free config recipe

Use when the user wants a free cross-border path that is faster than an existing
expendable setup and does not want to buy a VPS. MASQUE is WARP's HTTP/3-over-UDP-443
transport; unlike edgetunnel on Workers it is not a Cloudflare-ToS violation, and
it needs no server of your own. Official endpoints are shared Cloudflare IPs —
suitable for general browsing/video, not for logged-in AI accounts (shared
datacenter exit).

## Generate the config

1. Open `https://masque-converter.pages.dev/` in a browser.
2. Account tab WARP → click one-click Cloudflare registration. It creates a WARP
   identity in-browser and shows key/IP; no email and no Cloudflare login needed.
3. Settings: client `Clash`, transport `H3 · QUIC`. Keep the mandatory official
   IPv4 endpoint. Third-party endpoints are faster but carry privacy risk — only
   enable them when the user accepts that tradeoff.
4. Click `下载 Clash YAML`; download lands in the Playwright workspace
   (`.playwright-mcp/MASQUE-Clash-H3.yaml`) or the configured download dir.
5. Copy to an isolated mihomo dir (e.g. `~/.hermes/mihomo/masque/config.yaml`),
   never overwrite a working config in place.

## Config compatibility fixes (do these before starting)

- Validate first: `yaml.safe_load()` and print `proxies/groups/rules` counts and
  the set of proxy `type` values (should be `{'masque'}`).
- Converter output contains `GEOIP,private,国内直连,no-resolve`, which fails with
  Loyalsoldier `geoip.dat` (`country code private not found in GeoIP.dat`) and is
  fatal at startup. Delete that rule; the preceding `RULE-SET,private_ip` already
  covers private ranges.
- GeoIP.dat / GeoSite.dat are auto-downloaded on first start but the download can
  stall mid-write and the process exits. Pre-download both with `curl -sL` from
  the configured `geox-url` and check size + protobuf header before starting.
- Set `mixed-port` to a port not used by another proxy instance.

## Start it (macOS)

- **TUN needs root.** Running mihomo as a normal user logs
  `Start TUN listening error: configure tun interface: Connect: operation not
  permitted`. Start via `sudo` or a root LaunchDaemon.
- **Check for duplicate processes first.** Two mihomo processes on the same
  config log `bind: address already in use` on 9090/7890/1053; the newer process
  looks started (API may answer from the older one) but never applied the new
  config or TUN. Before each start: `pgrep -fl mihomo`, `pkill -9 -f mihomo`,
  then confirm `lsof -nP -iTCP:9090 -iTCP:7890 -sTCP:LISTEN` is empty.
- Prefer root TUN over system-proxy settings on macOS: `networksetup` writes
  persistent config while `scutil --proxy` stays `HTTPEnable: 0`, so App traffic
  silently bypasses the proxy. TUN with `auto-route: true` takes over globally
  with no dependence on either.

## Verify

- TUN up: `ifconfig | grep 198.18` shows the utun interface; log has no
  `error`/`fatal`.
- Global takeover: `curl --noproxy '*'` (no `-x`) to Google, YouTube, ChatGPT,
  and a domestic site — all should respond. This is the check that matters;
  explicit `-x` only proves the proxy port works.
- Throughput: `curl -o /dev/null -w '%{speed_download}' 'https://speed.cloudflare.com/__down?bytes=5000000'`
  run 3× with `--noproxy '*'`. Delay/health-check values are not throughput;
  use median real download when comparing against an existing link.
- Clear any leftover system proxy/PAC state (`networksetup -setwebproxystate off`,
  `-setsecurewebproxystate off`, `-setautoproxystate off`) and re-run the global
  check to confirm the result comes from TUN alone.
