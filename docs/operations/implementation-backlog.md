# Active implementation backlog — November 29, 2026

This list excludes source work that is implemented and only needs testing or
deployment. It replaces outdated planned-only statements in earlier dated status
entries. The [feature status](feature-status.md) retains the broader picture;
[combined return testing](ground-station-return-testing.md) retains acceptance
steps. Source implementation does not imply that anything new is running on the PC.

## 1. Omada vendor metrics and camera PoE controls

Implemented foundation: addresses/port wiring, HTTP/manual SNMP probes and an
optional cached SNMPv2c collector with standard system/explicit IF-MIB readings
on existing Network cards. See [SNMP monitoring](omada-snmp-monitoring.md).
Conditional POWER-ETHERNET-MIB reads/camera controls and verified-OID bridge
radio read/API/UI profiles are now implemented; see [standalone controls](standalone-omada-controls.md).
Still unfinished: verified EAP215-specific radio OID mappings, and any device-
specific standalone web adapter needed if installed firmware lacks these MIBs.
Actual MIB support, writable capability and physical mappings are unverified;
no endpoint or mapping is inferred from the model name.

Standalone direct-IP management is operator-confirmed; no controller is required
by the candidate path. Needed evidence: exact hardware/firmware versions, actual
MIB/read responses and compatible writable interface. Latest firmware varies by
hardware revision and does not itself establish the supported MIB objects.
Run the existing Omada inspection and record model/version from each device's
management page; do not export passwords, cookies or raw authentication captures.
IPs: switches `.100`, `.107`, `.108`; bridges `.101`, `.109`, all on
`192.168.1.0/24`. See [network reference](ground-station-network.md).

Only `.107` ports 1–3 are the planned camera-control targets after verification.
Bridge ports `.100:1` and `.107:4` remain connectivity-critical. Port 5 uplinks
are non-PoE. Do not infer SK-AM64B power control from its `.108:1` data connection.
If a supported interface is absent, keep inventory-only rather than inventing
endpoints or treating link disable as power off.

## 2. EcoFlow supported output-bank controls

Implemented foundation: developer-account enrollment probe, optional isolated
read-only cloud collector and Network card for SOC, aggregate input/output and
optional reported AC/12V DC watts/enabled state plus a device time estimate. Those
new optional fields follow community mappings and remain unverified on our model.
Still to implement after capability/load confirmation: explicit authenticated
bank controls with confirmation/read-back, unknown outcomes and no replay. Do not
promise individual outlet control or per-socket metering. The device estimate is
not guaranteed runtime, and 12V DC readings exclude USB outputs.

Needed evidence: successful developer enrollment, account region, device serial,
actual readable/control groups and which physical electronics each group powers.
Use [enrollment](ecoflow-enrollment.md); keep access/secret keys in private runtime
files, not chat/repository/Nix store. Both the PC and power station need internet
for this cloud path. Neither computer nor networking is powered by the controlled
outputs. If the account/model cannot enroll or support the intended action,
defer/drop that action rather than build an undocumented login workaround.

## 3. Liquid-specific operating UI/Grafana semantic mapping

Implemented foundation: legacy Liquid firmware/UI retained, selectable build
profile and profile-routing infrastructure. Still to implement: confirmed Liquid
sensor/actuator ownership/calibration mapping and minimal corresponding views,
using the current Commanding/Grafana design. Do not inherit Hybrid-test channel
meanings or enable automated fill.

Needed evidence: actual Liquid devices/connectors, local versus FSW ownership,
pressure ranges and channel/calibration details. Keep the existing Liquid path
until those facts are supplied. LC2 calibration is separately pending; existing
raw/voltage display is intentional and should not be replaced with guessed units.

## 4. Final cleanup and any scheduled retention policy

Implemented foundation: metadata-only artifact inventory and explicit input-pin
release. Actual reviewed file removal is still an operational task after accepted
current/recovery generations, input sets and pending publications are verified.
Any new scheduled GC/retention policy remains deferred until real reserve and
retention behavior is accepted. No broad generation deletion or Docker-volume
pruning is part of this backlog. See [cleanup inventory](artifact-cleanup-audit.md).

## Not unfinished implementation

Starlink now has an optional isolated terminal collector, cached read API and
Network card in source, default off. Its real firmware/schema/route and native
package acceptance remain pending; see [terminal monitoring](starlink-status-probe.md).
History/MQTT expansion is optional future work, not a current-card requirement.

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
