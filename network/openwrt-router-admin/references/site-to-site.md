# Site-to-site / remote LAN access on GL.iNet

Use when the goal is to reach the router's LAN from another site (or let two
LANs talk), NOT for outbound proxying. For outbound/cross-border choices see
`vpn-options.md`. The two tasks have opposite requirements: outbound only needs
the router to reach the internet; inbound needs the router to be *reachable*.

## Probe reachability before choosing a tool

- `ip route get 8.8.8.8` prints the WAN source and upstream gateway. A private
  source (e.g. `192.168.0.80` via `192.168.1.1`) means the router is itself
  behind another NAT — it has no public IPv4 and a plain WireGuard server on it
  cannot be dialed from outside.
- `ip -6 addr show <wan> | grep -i global` shows whether a global IPv6 exists.
  Check `firewall` UCI too: a `wan` zone with `input=DROP` and only
  `Allow-ICMPv6-Input` will drop inbound WireGuard UDP even when an IPv6 address
  is present. An accept rule plus the IPv6 endpoint is required.
- Check installed packages before promising capability:
  `opkg list-installed | grep -iE 'tailscale|zerotier|wireguard|wg-server'`.

## Decision table

| Situation | Fit | Why |
|-----------|-----|-----|
| Router WAN is private / double NAT, no upstream port-forward control | Tailscale or ZeroTier (overlay with hole-punching + relay) | No public endpoint needed; relay covers failed punching |
| Public IPv4 or controllable upstream port-forward | Native WireGuard server | Best throughput, no third-party account; needs inbound UDP accept on WAN zone |
| Global IPv6 available and upstream firewall controllable | WireGuard over IPv6 | Same as above but IPv6 endpoint; confirm the ISP prefix is stable |
| Upstream gateway is not yours and no IPv6 | Overlay only | No other route in exists |

## GL.iNet built-in WireGuard is a CLIENT, not a server

- `/etc/config/wireguard` with `wireguard.global` + a list of commercial
  providers (AzireVPN/Mullvad/NordVPN/…) and `/etc/gl-switch.d/wireguard.sh`
  calling the `wg-client` RPC are the outbound client templates.
- `kmod-wireguard` + `wireguard-tools` + `proto_wireguard.lua` only prove the
  protocol is usable; they do not provide a server UI. `gl-sdk4-wg-server`
  may be available in opkg but not installed — check before claiming the
  router "has WireGuard server".
- When the user asks "isn't the built-in WireGuard good enough?", answer from
  reachability: the protocol is fine, but on a private-WAN box the *server*
  role is the problem, not WireGuard itself.

## Tailscale on GL.iNet — procedure

1. Confirm packages (`tailscale`, `gl-sdk4-tailscale`) and the init script.
2. **Set the UCI enable flag before starting.** The init script's
   `start_service()` reads `tailscale.settings.enabled` and defaults it to 0;
   without `enabled=1` it exits silently and `tailscaled` never runs.
   ```sh
   uci set tailscale.settings.enabled=1; uci commit tailscale
   /etc/init.d/tailscale restart
   ```
   Symptom of a missed flag: `tailscale status` says
   `failed to connect to local tailscaled; it doesn't appear to be running`
   even after `start` returned success. Starting `tailscaled` by hand with
   `--tun=userspace-networking` works for a probe but skips the init script's
   `TS_DEBUG_FIREWALL_MODE=auto` and does not persist.
3. Bring up with LAN subnet advertisement:
   `tailscale up --advertise-routes=192.168.8.0/24 --accept-routes`.
   `--advertise-routes` exposes the LAN behind the router; `--accept-routes`
   lets this node use subnets advertised by peers.
4. Read the auth URL from stdout or `tailscale status`. Authentication needs
   the user's own Tailscale account — hand the URL over; do not try to guess
   or bypass credentials. This is the expected stopping point for an
   unattended run, not a failure.
5. After login, approve the advertised subnet route in the Tailscale admin
   console (routes are not approved automatically), then install Tailscale on
   the remote peer with the same account.
6. Verify from the remote peer (ping/ssh a LAN IP such as `192.168.8.1`), not
   from the router itself.

### Pitfalls

- Running `tailscale up` under a short `timeout` kills it before the auth URL
  is usable. Start it detached (`nohup tailscale up ... >/tmp/ts.log 2>&1 &`)
  and read the log, or use `tailscale status` which reprints the login URL.
- Use `[t]ailscaled` in `ps | grep` / `pkill` patterns so the agent's own
  command line does not match itself.
- The advertised subnet is inert until approved server-side; a logged-in node
  with no route still cannot reach LAN clients.

## Reporting standard

State which steps actually ran and where the run stopped (e.g. waiting on the
user's login), then give the single next action. Do not present a partially
configured overlay as a working tunnel.
