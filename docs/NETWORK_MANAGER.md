# Network Manager — implementation and safety

This document describes the staged implementation for issue #71. The
implementation is prepared in an unpublished batch based on the
feature/web-manager-matter branch. CI and hardware validation are still
pending; do not treat these features as verified on a Raspberry Pi.

## Authority and privilege boundary

- NetworkManager is the only authority for Ethernet, Wi-Fi, profiles,
  addresses and routes. WallVision does not write legacy interface files or
  invoke legacy Wi-Fi scripts.
- The HTTP process runs as the unprivileged wallvision account with
  NoNewPrivileges=yes.
- Mutations use a separate root-owned, socket-activated helper. Its Unix
  socket is root:wallvision, mode 0660; every accepted connection is
  independently authorized with Linux SO_PEERCRED and the exact installed
  wallvision UID.
- The helper accepts one bounded JSON request per connection. It rejects
  unknown operations/fields, malformed input, oversized requests and trailing
  data. Only typed allowlisted operations are accepted.
- Commands use fixed executable paths and argv arrays, never a shell. They
  have bounded time/output. Wi-Fi secrets are written to root-owned
  mode-0600 NetworkManager keyfiles, never argv, API status or logs.

## Adapters and connection profiles

All NetworkManager Ethernet and Wi-Fi devices are enumerated, including USB
adapters. Every mutation is scoped to an explicit interface and verifies its
current MAC address before applying. Enumeration order is never identity.

The Web Manager supports:
- Wi-Fi scanning on the selected adapter; open, WPA2-PSK and WPA3-SAE profiles.
- Multiple saved WallVision profiles and per-profile autoconnect priority.
  Only inactive profiles created by WallVision can be deleted through this UI.
- DHCP/static IPv4 and IPv6, gateway, DNS, default route metrics and static
  routes. Route destinations, next hops, address families and metrics are
  validated before a profile is written.
- Per-adapter route inventory, including default routes and metrics.

NetworkManager retains existing known-good profiles. WallVision creates a
candidate profile and does not edit the previous profile in place during the
trial.

## Apply, confirm and rollback

A network change is a transaction, not a fire-and-forget command:

1. Snapshot the currently active connection and adapter identity.
2. Create and activate a candidate profile while preserving the previous one.
3. Start an independent systemd rollback timer (90 seconds).
4. Return a one-time random confirmation token; only its SHA-256 hash is kept
   in root-owned transaction state.
5. The user reconnects to Web Manager at the new address and explicitly
   confirms with the transaction ID and token.
6. If the timer expires, activation fails, or the user requests rollback,
   WallVision restores the previous connection and removes only its candidate.

The browser may lose its connection when the address changes. If confirmation
is not completed, the timer restores the previous profile. The boot restore
service also rolls back any profile transaction that remained pending across a
power loss. Uninstall stops new broker requests and rolls back pending network
transactions.

## Camera discovery

ONVIF WS-Discovery can bind to a selected adapter's IPv4 address. When no
explicit subnet is supplied, the interface's current subnet is derived and
used to filter responses. Additional CIDRs are validated and combined as an
allow-list union with the primary subnet.

This remains multicast WS-Discovery; CIDRs filter returned addresses. It is
not an arbitrary unicast port scan and does not change firewall or routing
state.

## Camera port forwarding

Inbound camera forwarding is a separate, explicit opt-in feature. It is off
by default and is distinct from:
- routing between two local interfaces;
- WallVision's own RTSP playback;
- inbound NAT/DNAT to a camera.

Each rule requires an ingress and egress interface (with expected MACs), TCP
or UDP, external and camera ports, a private IPv4 destination, and an explicit
source CIDR. 0.0.0.0/0 is allowed only when the user enters it deliberately.
A newly added rule starts in a pending state with a separate 90-second
systemd rollback timer. The Web Manager receives a one-time token and must
confirm the rule after checking camera reachability. Only the token hash is
stored. Unconfirmed rules are removed on timeout and are also rolled back at
boot if power was lost before confirmation.

Rules are placed only in the dedicated ip wallvision nftables table. The
helper does not flush or replace unrelated tables or rules. It tracks rule
comments/handles and the prior net.ipv4.ip_forward value; disabling the last
WallVision rule restores the sysctl only if WallVision changed it. A systemd
oneshot service restores only confirmed rules after reboot. Package removal
deletes only WallVision-owned rules, stops their timers, rolls back pending
network transactions and restores its sysctl change.

The current implementation is IPv4 DNAT. Hairpin NAT, CGNAT and external
router/firewall behavior remain deployment constraints.

## Validation gates

### Automated tests — pending CI
Tests have been added for strict request validation, peer UID checks, stale
MAC rejection, keyfile escaping and secret redaction, profile priorities,
static routes, WPA3-SAE, transaction confirmation/rollback, CIDR validation,
nftables rule ownership and sysctl restoration. These tests have not yet been
run in the full CI matrix.

### Hardware acceptance — not performed
RegMon02 acceptance still needs multiple USB Ethernet/Wi-Fi adapters,
independent scan/connect/reconnect, DHCP/static addressing, multiple saved
networks and priorities, route metrics, wrong passwords, dropped browser
sessions, timed rollback, Ethernet recovery and explicit NAT enable/disable.

Development CI must not change any live Raspberry Pi or network. Hardware
acceptance requires the user's explicit authorization.
