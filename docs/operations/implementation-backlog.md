# Active implementation backlog — November 29, 2026

This list excludes source work that is implemented and only needs testing or
deployment. It replaces outdated planned-only statements in earlier dated status
entries. The [feature status](feature-status.md) retains the broader picture;
[combined return testing](ground-station-return-testing.md) retains acceptance
steps. Source implementation does not imply that anything new is running on the PC.

## 1. Automatic Starlink terminal collection and Network card

Implemented foundation: explicit status-only `crt-probe-starlink`, bounded and
filtered, plus separate generic WAN TCP monitoring. Still to implement: optional
background terminal collection, cached same-origin read API, stale/unavailable
handling and a read-only Network card. Keep the existing Network styling and
local commanding independent. Default off, no route changes, terminal control,
speed tests or cloud-account dependency. Distinguish terminal-reported ping/drop,
throughput and obstruction from generic WAN observations; unknown fields stay
unknown. History aggregation/MQTT publication can follow a verified use case;
they are not prerequisites for a current-status card.

This is the next software block and can be developed with synthetic responses.
Before enabling it, record the actual model/firmware and the filtered probe result.
Use [the probe guide](starlink-status-probe.md), including the management-route
check. Schema/route assumptions remain unverified until that hardware check.

## 2. Real Omada management adapters and camera PoE controls

Implemented foundation: addresses/port wiring, static inventory, status API/card
infrastructure and a bounded read-only management reachability inspection. Still
to implement: authenticated model/firmware-specific link/PoE reads for ES205GP,
bridge association/signal/rate/uptime metrics where supported, then explicit
camera-port power operations with confirmation, read-back and no automatic retry
for an unknown outcome. A reachable login page is not a verified management API.

Needed evidence: installed hardware/firmware versions, standalone versus
controller management, available documented interface, and actual read responses.
Run the existing Omada inspection and record model/version from each device's
management page; do not export passwords, cookies or raw authentication captures.
IPs: switches `.100`, `.107`, `.108`; bridges `.101`, `.109`, all on
`192.168.1.0/24`. See [network reference](ground-station-network.md).

Only `.107` ports 1–3 are the planned camera-control targets after verification.
Bridge ports `.100:1` and `.107:4` remain connectivity-critical. Port 5 uplinks
are non-PoE. Do not infer SK-AM64B power control from its `.108:1` data connection.
If a supported interface is absent, keep inventory-only rather than inventing
endpoints or treating link disable as power off.

## 3. EcoFlow supported output-bank controls and additional metrics

Implemented foundation: developer-account enrollment probe, optional isolated
read-only cloud collector and Network card for SOC and aggregate input/output.
Still to implement, after capability confirmation: supported AC/DC bank status,
explicit authenticated bank controls with load mapping, confirmation/read-back,
unknown outcomes and no replay; optional additional readings exposed by the model.
Do not promise individual outlet control or per-socket metering. Remaining-time
estimates and bank-level watts are optional only when actual fields/meaning are
confirmed, not replacements for aggregate readings.

Needed evidence: successful developer enrollment, account region, device serial,
actual readable/control groups and which physical electronics each group powers.
Use [enrollment](ecoflow-enrollment.md); keep access/secret keys in private runtime
files, not chat/repository/Nix store. Both the PC and power station need internet
for this cloud path. Neither computer nor networking is powered by the controlled
outputs. If the account/model cannot enroll or support the intended action,
defer/drop that action rather than build an undocumented login workaround.

## 4. Liquid-specific operating UI/Grafana semantic mapping

Implemented foundation: legacy Liquid firmware/UI retained, selectable build
profile and profile-routing infrastructure. Still to implement: confirmed Liquid
sensor/actuator ownership/calibration mapping and minimal corresponding views,
using the current Commanding/Grafana design. Do not inherit Hybrid-test channel
meanings or enable automated fill.

Needed evidence: actual Liquid devices/connectors, local versus FSW ownership,
pressure ranges and channel/calibration details. Keep the existing Liquid path
until those facts are supplied. LC2 calibration is separately pending; existing
raw/voltage display is intentional and should not be replaced with guessed units.

## 5. Final cleanup and any scheduled retention policy

Implemented foundation: metadata-only artifact inventory and explicit input-pin
release. Actual reviewed file removal is still an operational task after accepted
current/recovery generations, input sets and pending publications are verified.
Any new scheduled GC/retention policy remains deferred until real reserve and
retention behavior is accepted. No broad generation deletion or Docker-volume
pruning is part of this backlog. See [cleanup inventory](artifact-cleanup-audit.md).

## Not unfinished implementation

These already have source implementations and are tracked in the return checklist:
PC boot/kiosk persistence, board Ethernet/OSPI and FIT deployment, independent SSH
identities/enrollment tooling, normal build routing/publication/cache receipts,
locked-source fetching/static preparation/pins/portable input transfer, manual
Shelly RPC/UI, source UNIX-time/session ordering, Hybrid/Hybrid-test/LC2 profile
support and source-time charts, CSV storage guard, telemetry rate configuration
and the throughput report. Hardware use can reveal fixes, but awaiting a test is
not missing implementation. The 50 Hz target is not proven; default stays 10 Hz.

Shelly addresses/load mapping and native signing/build/cache role enrollment are
configuration/acceptance inputs for existing implementations, not reasons to
create competing adapters or another build flow. Existing network, SSH, device
power and manual actuation acceptance steps remain in the combined checklist.

Safari camera work is excluded from the active backlog by the operator's request.
