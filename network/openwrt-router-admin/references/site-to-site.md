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
| Remote peer is on 4G/CGNAT (no public IP) | Overlay only (Tailscale/ZeroTier) | No inbound endpoint exists; port-forward impossible; hole-punch/relay is the only path |

## Site-to-site requires non-overlapping LAN subnets

Both sides must use different LAN ranges. If both LANs are `192.168.8.0/24`,
subnet routes can never work — the destination is indistinguishable from the
local network. Before setup, change the remote side to a distinct range
(e.g. `10.9.0.0/24` or `192.168.9.0/24`) and confirm with `ip -br addr` on each
side. This is the first thing to check when "the tunnel is up but the other LAN
is unreachable".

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
   the remote peer with the same account. The remote peer must also be started
   with `--accept-routes`, otherwise it joins the tailnet but won't install the
   advertised LAN route.
6. Verify from the remote peer (ping/ssh a LAN IP such as `192.168.8.1`), not
   from the router itself.

## Proving subnet approval with netmap (do not trust the UI alone)

Advertisement and approval are two distinct states, and neither the CLI nor a
casual page glance distinguishes them reliably. Read the netmap directly:

```sh
ssh router 'tailscale debug netmap 2>/dev/null' > /tmp/nm.txt
python3 -c "
import json
s=open('/tmp/nm.txt').read(); d=json.loads(s[s.find('{'):])
sn=d['SelfNode']
print('advertised:', (sn.get('Hostinfo') or {}).get('RoutableIPs'))  # what it ASKS for
print('approved:  ', sn.get('AllowedIPs'))                          # what control plane GRANTS
"
```

- `Hostinfo.RoutableIPs` containing `192.168.8.0/24` means the node *advertised*
  the route. It does **not** mean approval happened.
- Approval is true only when `192.168.8.0/24` appears in `AllowedIPs`. Check both
  `SelfNode.AllowedIPs` on the router's netmap and the peer's view via
  `tailscale status --json` (the advertised node's `AllowedIPs` from a peer's
  perspective). If `AllowedIPs` still shows only the `/32` Tailscale IP after a
  UI "approve", the save did not persist.
- Control-plane propagation is not instant: allow a few seconds, then reload
  the netmap before concluding failure. But if a page reload still shows
  `Awaiting Approval`, approval genuinely did not stick.

### Web-console approval pitfalls
- Approving subnet routes is a **control-plane web operation** — the CLI has no
  `approve` subcommand and cannot do it locally. If CDP/browser tooling is
  unavailable, this step legitimately belongs to the user; hand over the exact
  button path (Machines → device → Subnets → Edit → check route → Save).
- Driving a React admin console through `osascript ... execute ... javascript
  "..."` (Chrome without a CDP port) can read page state and even click, but
  React's synthetic event system often ignores programmatic `click()` /
  `dispatchEvent`; a form `requestSubmit()` may close the dialog and flash
  "Approved" in the DOM while **no backend write occurred**. Always re-read the
  netmap after an automation-driven "save" — never call it done from the dialog
  closing or a transient "Approved" string. A real user gesture (physical
  system-level click) is what actually persists; if that is blocked by a safety
  guard, stop and hand the step to the user rather than reporting success.
- Verify the auth URL step too: `tailscale status` reprints `Log in at: ...`
  while waiting; the URL is time-limited and can be regenerated by rerunning
  `tailscale up`.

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
