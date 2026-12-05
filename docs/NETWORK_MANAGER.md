# Network Manager — implementation and safety design

This document defines the implementation boundary for issue #71. The existing
`/api/network` and `/api/network/wifi/scan` endpoints remain read-only until
the complete mutation path and its rollback tests are available.

## Authority and privilege boundary

- NetworkManager is the only authority for Ethernet, Wi-Fi, connection
  profiles, addresses and routes. Do not write interfaces files or invoke
  legacy Wi-Fi scripts.
- The WallVision HTTP process continues to run as the unprivileged
  `wallvision` account with `NoNewPrivileges=yes`. Do not add broad sudo or
  polkit permissions.
- Mutations go through a separate root-owned, systemd socket-activated helper.
  The socket is owned by `root:wallvision`, mode `0660`; the helper must also
  verify the connecting process UID with `SO_PEERCRED` against the installed
  `wallvision` UID. Socket filesystem permissions alone are not the authorization
  check.
- The helper accepts one bounded JSON request per connection. It rejects
  unknown operations, unknown fields, oversized input, invalid UTF-8, trailing
  data and malformed values. Requests contain typed fields, never command
  strings, shell fragments, arbitrary paths or arbitrary NetworkManager
  properties.
- Every subprocess is launched with an argument vector (never a shell), a
  fixed executable path, a bounded timeout, bounded output and a minimal
  environment. Secrets must not appear in argv, logs, status files or API
  responses.

## Adapter identity

Every write request identifies both the interface name and the expected
hardware identity (MAC when available), plus the operation's connection UUID
when modifying a saved profile. The helper re-reads NetworkManager inventory
immediately before applying the operation and rejects a stale or mismatched
selection. Enumeration order is never an identity.

Built-in, USB and virtual devices are displayed separately. Wi-Fi scan,
connection, DHCP/static address, route and metric operations are scoped to the
explicit adapter. Multiple saved Wi-Fi profiles and their autoconnect priority
remain independent per adapter.

## Connection profile handling

NetworkManager owns all persistent profiles. The implementation must preserve
existing known-good profiles and avoid editing them in place during an
unconfirmed change. A candidate profile is created for the selected adapter,
activated, and retained only after confirmation. Wi-Fi secrets are written
only through a root-owned mode-0600 NetworkManager keyfile; they are never
passed as command-line arguments. Keyfile parsing/escaping and profile
generation require dedicated tests.

DHCP/static IPv4, IPv6 method, address/prefix, gateway, DNS, route metrics and
autoconnect priority are validated as typed values before a profile is written.
The UI shows the effective routes and default-route metrics when multiple
interfaces are active.

## Apply / confirm / rollback transaction

A remote change is never committed merely because NetworkManager accepted it.

1. Snapshot the currently active connection/profile identity for the selected
   interface and write a root-owned transaction record.
2. Create and activate the candidate profile. Keep the previous profile intact.
3. Start a bounded systemd rollback timer (initial target: 90 seconds). The
   timer is independent of the Web Manager process and survives its restart.
4. Return a one-time random confirmation token to the authenticated browser.
   Do not log or persist the token in plaintext.
5. The browser reconnects to WallVision at the new address and explicitly
   confirms. Confirmation is accepted only for the matching pending
   transaction and token, then cancels rollback and marks the candidate
   profile committed.
6. On timeout, helper restart, failed activation, stale transaction or
   explicit cancellation, reactivate the previous connection and remove only
   the candidate profile/rules created by that transaction.

Ethernet recovery must remain available where physically possible. The UI
warns that the current browser session may be interrupted and shows the
rollback deadline. A lost browser session is not treated as confirmation.

## Camera discovery and port forwarding

Camera discovery selects an adapter and derives its local subnet from the
selected interface; additional CIDR ranges are explicit user input and are
validated before scanning. Discovery does not change firewall or routing state.

Camera forwarding is a separate, opt-in feature and is off by default. It is
not the same as:
- routing between two locally connected interfaces;
- WallVision opening an RTSP stream for its own decoder;
- exposing an inbound camera service through NAT.

Forwarding rules are owned by a dedicated WallVision firewall table/chain.
Never flush or rewrite unrelated firewall rules. Validate interface names,
protocol, source/destination ports, destination address and conflicts before
applying. Record exactly which rules and forwarding sysctls WallVision changed
so rollback/removal affects only those resources. No rule is enabled as a side
effect of discovering or adding a camera. IPv4/IPv6, hairpin NAT, CGNAT and
external-router limitations must be explained in the UI.

## Validation gates

### Automated tests
- Adapter identity, stale-MAC and exact-interface selection.
- SSID/keyfile escaping, password redaction and no secret in argv/log output.
- IPv4/IPv6/CIDR/route metric and port-range validation.
- Strict broker JSON schema, size limit, peer-UID rejection and operation
  allowlist.
- Candidate profile creation, activation failure and preservation of the
  previous profile.
- Transaction state transitions, duplicate confirmation, timeout rollback,
  helper restart recovery and cancellation races.
- nftables rule validation, isolated table ownership, atomic apply/removal and
  restoration of prior forwarding sysctl state.
- Mocked NetworkManager and firewall command integration tests.
- Browser tests for explicit adapter selection, reconnect/confirm flow and
  clear rollback countdown.

### Hardware acceptance
On RegMon02 with multiple USB Ethernet and Wi-Fi adapters attached:
independent scan/connect/reconnect, multiple saved networks and priorities,
DHCP/static address, route metrics, wrong password, dropped browser session,
timed rollback, Ethernet recovery, forwarding enable/disable, interface
binding, port conflicts and absence of unintended exposure.

No live Raspberry Pi or network mutation is part of development CI. Hardware
acceptance is a separate release gate and requires the user's explicit
authorization to change the device/network.
