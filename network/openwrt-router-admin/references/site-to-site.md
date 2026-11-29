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
  `approve` subcommand and cannot do it locally. When the user says "go operate
  the webpage" / "go check", drive it first with osascript JS (read state,
  then the React-aware submit sequence below) instead of immediately handing
  the steps back. If CDP/browser tooling is genuinely unavailable or a safety
  guard blocks the physical click, this step legitimately belongs to the user;
  hand over the exact button path (Machines → device → Subnets → Edit → check
  route → Save) and report honestly where you stopped.
- Driving a React admin console through `osascript -e 'tell application
  "Google Chrome" to execute active tab of front window javascript "..."'`
  (Chrome without a CDP port) works for reading state. React's synthetic event
  system ignores a bare `.click()` / `dispatchEvent('click')` on controlled
  checkboxes — the checkbox visually checks but the form never submits. The
  combination that persists: set the checkbox via the native prototype setter,
  dispatch `input` **and** `change`, then submit the form with `requestSubmit()`:
  ```js
  var setter=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'checked').set;
  setter.call(c,true); c.dispatchEvent(new Event('input',{bubbles:true}));
  c.dispatchEvent(new Event('change',{bubbles:true}));
  form.requestSubmit();   // NOT button.click()
  ```
- Never call an automation-driven "save" done from the dialog closing or a
  transient "Approved" string. Confirm in the netmap — and allow for
  control-plane propagation delay: `AllowedIPs` may lag the UI by tens of
  seconds. Re-read after a wait before declaring either success or failure;
  only a still-`Awaiting Approval` page reload after the delay means it did not
  stick. If a physical click is needed and a safety guard blocks it, hand the
  step to the user rather than reporting success.
- Verify the auth URL step too: `tailscale status` reprints `Log in at: ...`
  while waiting; the URL is time-limited and can be regenerated by rerunning
  `tailscale up`. **Once you hand an auth URL to the user, freeze tailscaled
  until you have verified the result.** Restarting tailscaled, re-running
  `tailscale up` / `tailscale login`, or regenerating the URL rotates the
  pending auth session — an authorization the user just completed then lands
  on a stale session and verification reports `Logged out` with a *new* URL,
  which looks like the user's click failed when it actually didn't apply to
  the current session. Read-only `tailscale status` is the only safe action
  between handoff and verification.

### Pitfalls

- Running `tailscale up` under a short `timeout` kills it before the auth URL
  is usable. Start it detached (`nohup tailscale up ... >/tmp/ts.log 2>&1 &`)
  and read the log, or use `tailscale status` which reprints the login URL.
  Similarly, `tailscale login` itself can return `context deadline exceeded`
  while the daemon's own `Log in at:` URL is perfectly valid — use the URL
  from `tailscale status`, not the standalone `login` command's output.
- **After two failed login handoffs, stop asking the user to click and
  diagnose control-plane reachability first.** A health message still saying
  `unexpected EOF` / `connection reset by peer` means the register POST never
  reached the control plane, so no fresh URL will log the node in. Fix the
  DNS/fake-ip cause, confirm the message flips to `Logged out. Log in at:
  <url>`, and only then hand the URL over. Repeatedly sending a user
  time-limited URLs while the control plane is unreachable reads as flailing
  and burns trust — report the blocker and the single fix instead.
- `tailscale up` refuses a partial flag set once non-default flags exist:
  `changing settings via 'tailscale up' requires mentioning all non-default
  flags`. Re-run with every flag together (e.g.
  `tailscale up --accept-routes --advertise-routes=<lan> --advertise-exit-node`)
  or add `--reset`; repeating the bare command does nothing.
- Use `[t]ailscaled` in `ps | grep` / `pkill` patterns so the agent's own
  command line does not match itself.
- The advertised subnet is inert until approved server-side; a logged-in node
  with no route still cannot reach LAN clients.
- **Never run `tailscale up --force-reauth` over a remote SSH link** (the flag's
  own help warns against it). It drops the node's login state immediately; a
  `tailscaled` that can no longer reach the control plane then enters a
  respawn crash loop (log floods `TPM: error opening ...` — that line itself is
  benign, the crash loop is not). Recovery requires re-authentication, which
  is exactly what you cannot do reliably through a link that just went down.
- **fake-ip DNS breaks Tailscale re-registration on OpenClash routers.** With
  `fake-ip` DNS, `nslookup controlplane.tailscale.com` resolves to a synthetic
  `198.18.x.x`; tailscaled's register POST then fails with `unexpected EOF` /
  `connection reset by peer`, health shows `You are logged out`, and the node
  goes offline. Check the resolution with `nslookup controlplane.tailscale.com`
  and compare to a real resolver. Verify a candidate real IP with
  `curl --resolve controlplane.tailscale.com:443:<ip> https://controlplane.tailscale.com/`
  (HTTP 302 = reachable). The durable fix is to stop sending that hostname
  through fake-ip (a verified `/etc/hosts` pin or a DNS override); toggling
  `router_self_proxy` does not fix it because the fake answer comes from DNS,
  not the proxy route. Treat this as a recovery path, not a routine step.
- **Check the fake-ip pool size, not just that the answer is synthetic.** On
  this router `ip addr show utun` reports `198.18.0.1/30` (only .0–.3), while
  DNS hands out e.g. `198.18.0.8` — an address outside the TUN's own subnet,
  so it is unroutable and the register POST dies with EOF. Compare the returned
  `198.18.x.x` against the utun prefix; an out-of-range answer is the concrete
  cause. A successful `/etc/hosts` pin shows up as the health message changing
  from `unexpected EOF` / `connection reset by peer` to `Logged out. Log in at:
  <url>` — that transition proves the control plane is reachable again and
  only re-authentication remains. Reaching that state is progress, not another
  failure.
- **Do not turn off `router_self_proxy` to "make Tailscale faster"** — DERP
  region selection did not change when it was toggled in testing, so the
  experiment only risks stranding the link. Router DERP probes may show a
  far region (e.g. sfo) while the phone uses sin; that mismatch is a relay
  symptom, not something this toggle fixes. IPv6 direct between two peers can
  be excellent (tens of ms) while the router ↔ phone path still relays; do not
  promise low latency until the peer's own path is measured with
  `tailscale ping` (look for `direct` vs `via DERP`).

## Remote device using the router's proxy (Exit Node vs explicit proxy)

Two ways for a 4G phone to reach the internet through the home router's
OpenClash; pick before configuring anything:

- **Exit Node (preferred, zero per-app config):** on the router,
  `tailscale up --advertise-routes=<lan> --advertise-exit-node --accept-routes`,
  approve the exit-node capability in the console, then the phone selects this
  node as exit node. All phone traffic is carried in the tunnel and the
  router's TUN proxy handles the outbound leg. No proxy host/port or credentials
  on the phone. Verify from the phone with an exit-IP check.
- **Explicit proxy:** phone's proxy-capable app points at `<router-tailscale-ip>`
  or the LAN IP on the proxy port. This requires the phone to reach that IP via
  subnet routes (Accept Routes on the peer) **and** credentials if the router
  has proxy auth enabled. See the OpenClash authentication pitfall in the main
  SKILL.md before choosing this route.

## Reporting standard

State which steps actually ran and where the run stopped (e.g. waiting on the
user's login), then give the single next action. Do not present a partially
configured overlay as a working tunnel.
