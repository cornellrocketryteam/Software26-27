# Ground/fill-station feature status — November 29, 2026

Current integrated candidate: [full hardware-session coverage](integrated-hardware-test.md).
The November 30 update implements the `.108:1` confirmed-splitter board PoE
exception, recovered LC2 raw-count scaling (units unconfirmed), CSV schema 4,
documented EcoFlow read mappings, and installation of operator tools/Git/Python.
The Linux device package now passes 105 actual package checks after correcting
hashed test filenames. New full PC/OSPI build and physical acceptance results
must be recorded separately; older historical entries below are not current
claims that these source features are absent.

This separates earlier operator acceptance from current implementation. The latest
combined source has not been deployed during the hardware-access gap. Earlier
successful tests do not prove every newly committed change is running on the PC.

| Feature | Current state | Still needed |
| --- | --- | --- |
| NixOS mini PC, wired LAN and local service startup | Earlier operator-confirmed installation/operation | Verify latest accepted generation is the persistent boot default |
| Board Ethernet at .106, local OSPI boot, telemetry and reboot recovery | Earlier operator-confirmed | Rebuild/deploy and repeat smoke test for the final combined candidate |
| Original manual Commanding/Recovery UI, automated fill removed | Earlier operator-confirmed commanding/recovery; source retained | Latest combined candidate and profile-aware variants |
| Grafana telemetry/cameras, dual monitors, one-monitor fallback | Earlier operator-confirmed; current source checked with mocks | Latest physical activation/reboot; Safari unsupported and excluded from active scope |
| Solenoid QD on SV5 | Driver/protocol/profile/client changes implemented and host-tested | Separate physical release/continuity acceptance; off is not reconnection |
| ADS7128 selectable device, existing PRU PWM support | Existing source available; preserved by current work | Device-specific physical validation as used; not newly validated here |
| Ethernet image slimming | Wi-Fi stack removed in source; saved kernel configuration checked | Latest complete FIT build/boot/size comparison |
| Native x86-to-ARM OSPI builds | Earlier operator reported successful Liquid/Hybrid builds; current graphs evaluate | Latest complete release through the normal worker path |
| Signed cache reads | Earlier real trusted/invalid-signature and Mac OSPI fetch checks passed | Optional normal-client installation/verification and final persistence |
| Build routing, publication, receipts, retention and outage recovery | CLI/backend source and host tests implemented | Real normal-daemon worker, archive enrollment, interrupted transfer/GC/outage acceptance |
| Independent SSH | Shared contributor keys configured, including Kaleb; local board-key setup and per-role worker/publication identities implemented | PC-owned deployment-key enrollment, real role authentication and reboot checks |
| Explicit FIT deployment CLI | Manifest/hash/partition checks and attempt records implemented; fake-transport tests pass | Real manifest-based deployment through enrolled PC identity |
| Reduced GitHub image CI / FlakeHub dependencies | Repo inputs use GitHub pins; image workflow is manual OSPI-only with no FlakeHub cache action | Run revised workflow; verify offline input preparation and local tool dependencies |
| Offline input preparation / portable transfer | Locked-source fetch, static cache preparation, explicit pins and local file-cache export/import implemented and host-tested | Full-size signed transfers, retention/reboot and actual offline evaluation/build acceptance |
| Cleanup | Read-only artifact audit implemented/tested; some superseded local artifacts removed | PC inventory and reviewed removals; any scheduled GC only after persistence and retained-release acceptance |
| Network page and inventory | Status UI/backend and manual Shelly controls implemented and host/browser-tested; Omada shows recorded inventory only | Deploy latest PC candidate; actual Omada metrics/control adapter still needed |
| Omada switches / wireless bridges | Standard reads plus conditional standard-MIB camera PoE API/UI and verified-OID radio profile path implemented; shipped disabled | Actual PSE support/mapping/write acceptance; verified EAP215 radio mapping or model-specific web adapter still needed |
| Shelly plugs | Local RPC backend and manual control UI implemented/tested; two entries intentionally disabled | Addresses, identities/load mapping and real on/off/read-back acceptance |
| Three operating-profile definitions | Definitions, opt-in compiler and runtime sensor/FSW policy implemented and host-tested | Native build and physical acceptance; Liquid mapping; saved base wiring retained |
| MQTT source timestamps, ordering and deduplication | Producer metadata, SQL storage/deduplication, explicit sessions and profile source-time charts implemented and host/PostgreSQL-tested; arrival partition retained | Timescale/EMQX acceptance, physical LAN clock validation and deployed session/chart acceptance |
| hybrid-test image with LC2 | Paired image target, firmware routing, LC2 raw/voltage plus operator-confirmed recovered scaling, CSV schema 4 and profile-aware UI/Grafana implemented and host-tested | Native OSPI builds and combined hardware acceptance |
| Hybrid/Liquid/test UI and Grafana variants | Commanding runtime-profile routing and views implemented/tested with original styling; legacy Liquid retained | Normal Hybrid and Hybrid-test Grafana implemented/SQL tested; Liquid mapping and real combined deployment remain |
| Starlink / WAN health | Generic TCP probes plus manual terminal probe and optional isolated terminal collector/Network card implemented; defaults off | Native package, real terminal model/schema, route, outage and reboot acceptance |
| EcoFlow RIVER 2 Pro | Enrollment probe, isolated collector/card with optional AC/12V/USB-C/time readings and opt-in shared AC controls implemented; disabled by default | Account/model/REST verification, live readings and switching; no USB-C or per-socket controls; board power cycling planned separately through `.108:1` PoE splitter |

The [implementation checkpoint](implementation-status.md) records check scope and
remaining native/VM/hardware validation. The [combined return checklist](ground-station-return-testing.md)
collects the later hardware session. The [profile definition guide](../../fill-station/docs/OPERATING_PROFILES.md)
explains the new foundation and its explicit limits. Planning/research remain local.

For only work that still needs implementation or a capability decision, see
[the active implementation backlog](implementation-backlog.md). Completed-source
features that merely await deployment/testing are excluded from that shorter list.

LAN time is now implemented and module-tested; native/image/physical acceptance
is pending. See [LAN time](lan-time.md). No latest candidate has been deployed.

Generated Grafana now has explicit session selection and sequence-based latest
fill values; deployment/browser acceptance is pending. See [session guide](grafana-sessions.md).

LC2 v2 MQTT/storage support is implemented and host-tested; native/image activation, live broker/ADC, profile UI and physical CSV acceptance remain pending. See [LC2](lc2-telemetry.md).

Paired Hybrid/Hybrid-test image selectors and CLI routing now exist and are graph/host tested; full images, consumer variants and physical acceptance remain pending. Liquid remains on its current wiring.

Profile-aware CSV schema3 now records named sensors/validity, LC2 raw/voltage, owner-correct actuator state and independent CSV time identity. Host formatter/file checks pass; board mount/retention/performance and physical recordings remain pending.


## Output diagnostics and combined handoff — November 23

Hybrid/Hybrid-test now emit v3 IG1/IG2/QD output intent and continuity with
independent validity. Migration 006, operating Grafana cards and CSV schema 3
carry them through without changing default FillOps or Commanding layouts.
Board deployment public keys now have a separate board-only file; contributor
PC access stays separate. No real key was enrolled and no hardware deployed.
See [diagnostics](output-diagnostics.md) and the ordered
[combined build/deploy/test handoff](combined-return-handoff.md).
Hardware, native image builds, offline input availability, actual SSH enrollment,
and worker/publication admission remain acceptance gates, not assumed passes.


## Persistent CSV capacity guard — November 23

Pinned MixOS already binds DATA `/state/var` onto `/var` before application init;
the earlier persistence uncertainty is resolved at source level. CSV now verifies
that writable mapping and periodically checks space/inodes off the executor.
It reserves 32 MiB/128 inodes, debits each write, and stops the CSV task at
128 MiB per recording or capacity/probe failure. No automatic pruning, rotation,
actuation, or UI recording alarm was added. Other processes can still use disk.
Commanding/MQTT continue independently. Native Linux probes, actual reboot
retention, sustained performance and disposable-fixture limit acceptance remain
pending. See [CSV storage policy](../../fill-station/docs/CSV_LOGGING.md).


## Omada read-only inspection — November 24

Candidate package adds `crt-inspect-omada`, a manual fixed-inventory plan/probe
command for the three switches and two bridges. Bounded root HTTP/HTTPS checks
return reachability/status and unverified TLS fingerprints only; no login,
redirect following, polling adapter or power control. Host fixture tests pass.
Later run it on the mini PC and collect installed model/revision/firmware,
standalone/controller mode and available metric labels from existing management
UIs. All Omada adapters remain disabled. See [inspection steps](omada-inspection.md).


## Operating pressure source-time charts — November 24

Hybrid/Hybrid-test pressure histories now use qualified source frame-assembly
time, split clock generations into separate series and select the greatest
sequence for equal timestamps within a generation. Unknown source time is omitted;
latest cards remain sequence-based. Original/default FillOps remains arrival-based.
Generated SQL host checks cover ordinary/time-partitioned PostgreSQL; Grafana
rendering, hardware LAN clock and real Timescale query costs remain pending.
See [source-time chart acceptance](source-time-charts.md).


## Planned telemetry rate increase — November 24

Target 50 Hz fill-station-to-ground-station telemetry, pending measurement and
load/latency/commanding acceptance. No rate change or performance claim yet.
The [return checklist](ground-station-return-testing.md#telemetry-throughput-target-50-hz--november-24)
includes staged throughput, sample-age, backlog, storage and recovery checks.


## Telemetry-rate test preparation — November 24

Candidate adds `fillStation.telemetryRateHz` (1–50, default 10), explicit init
environment and ten-second local publisher accounting. Summaries distinguish
local queue acceptance, rejection, encoding failures and work overruns; no broker
or delivery success is inferred. Existing QoS, queue size, ADC/CSV/UI behavior and
10 Hz default remain. Host/Nix checks pass; native images and staged 10/20/25/50 Hz
end-to-end load/latency/commanding/recovery acceptance remain pending. See
[rate configuration and testing](telemetry-rate-testing.md).


## Receiver throughput report — November 24

Candidate `crt-telemetry-throughput` generates bounded READ ONLY SQL for an explicit
publisher session/window: stored receipt rate, internal sequence gaps, receipt
timestamp-order regressions/ties and optional operator-qualified signed latency.
No automatic clock or loss claims; duplicate rejections/broker rates need separate
evidence. Disposable ordinary/partitioned PostgreSQL reader-role checks pass;
actual Timescale plans, container command and sustained 50 Hz remain pending.
See [receiver report](telemetry-throughput-report.md).


## Offline static-input audit — November 24

Candidate `platform offline-audit --drv ...` inspects local daemon metadata and
registration for full static source/derivation/fixed-output inputs. Missing and
unverifiable states stay separate; unknown/dynamic metadata cannot pass. It never
builds, fetches, creates GC roots or marks an offline build validated. Fixture
and inert real-derivation checks pass; actual combined PC/board graphs, retained
input preparation and network-isolated native builds remain pending. See
[offline audit](offline-input-audit.md).


## Explicit offline input pins — November 24

Candidate `offline-pin` requires a fresh passing static audit, registers one
metadata-only local GC root and verifies required closure references before a
receipt. No realization/fetch/admission change; dry-run audits without writing.
Local status exposes recorded/partial state; eight-pin capacity never evicts.
Fixture and real metadata-only checks pass, but mini-PC reboot/persistence,
concurrent GC, full graph and network-isolated builds remain pending. Explicit `offline-unpin` releases one managed root/partial attempt without store
deletion or GC, preserving archived records. See [input pins](offline-input-pins.md).


## Scope update — November 24

Safari camera compatibility is excluded from the active backlog. Continue using
Chrome/Chromium. Reconsider only if the operator explicitly adds it back at the
end; it is not a blocker for the remaining work or combined acceptance.


## Manual Shelly UI controls — November 24

Existing Network cards gain explicit on/off confirmation, memory-only operator
token and relay readback handling. Backend independently requires per-plug write
opt-in plus an assigned load. Fresh status and exact load/address are rechecked;
pre-write polls cannot overwrite post-request state, unknown outcomes lock with
no automatic retry. Both shipped unknown-address plugs remain disabled. Host and
mocked browser checks pass; actual mapping, firmware, authorization enrollment,
PC deployment and physical relay/load acceptance remain pending. Omada remains
inspection-pending. See [Shelly controls](shelly-controls.md).


## Cache-only input preparation — November 24

Candidate `offline-prepare` copies only missing static roots from an explicit
HTTP(S) cache/public key under Nix signature policy, re-audits and optionally
registers metadata-only input pins. No compilation, raw source fetch, fallback
cache, global trust or admission change. Incomplete copies cannot claim prepared
or pin success. Host/injected checks pass; actual imports/signature rejection,
interrupted transfers, full graphs and isolated builds remain pending. Full
source fetching/evaluation input retention and portable prepared-set transfer
are still separate work. See [cache preparation](offline-cache-preparation.md).


## Locked flake evaluation sources — November 24

Candidate `flake-inputs` computes/checks version7 immutable GitHub locked source
paths without fetching/evaluating a flake, and optionally retains a complete
present set through metadata-only pins with lock-digest evidence. Unknown types,
missing sources and failed registration never claim coverage. Current Mac audit
found seven of nine sources missing; a two-present-source pin/release fixture
passed. Full mini-PC source preparation, reboot/offline evaluation and normal
contained builds remain pending. See [locked sources](locked-flake-sources.md).


## Optional WAN TCP observations — November 26

Candidate adds explicit-target background TCP monitoring and an independent cached
WAN card on Network devices. No target/default public traffic, raw-socket privilege
or online boot dependency. Recent failures and successful connection timing are
not packet loss or Starlink terminal/radio health. Host/Nix/mock-browser checks
pass; actual mini-PC routes, IP policy, WAN interruption/recovery and terminal
integration remain pending. Local telemetry/control is not gated by WAN status.
See [WAN probe scope and acceptance](wan-probes.md).

## Explicit locked-source fetching — November 29

`flake-fetch` now previews missing locked GitHub source trees and, with explicit
`--execute`, imports hash-verified archives before a fresh local inspection.
Optional pins are gated on complete preparation and the unchanged lock digest.
Host tests and a tiny real local Nix archive/hash fixture passed; no live project
download or full offline build was performed. Source/dependency portable transfer,
full offline evaluation and image builds remain separate work. See
[source preparation](locked-source-fetch.md).

## Locked sources from any fetcher — December 7

`flake-inputs` and `flake-fetch` now accept any locked input with a SHA256
`narHash`, so the lock's Codeberg mixos (git) and nixos.org nixpkgs (tarball)
are covered. `flake-fetch --execute` downloads through `nix flake archive`
instead of building GitHub tarball URLs. A Mac run restored a deleted Codeberg
source, pinned the set and passed `flake-inputs` with outbound IP traffic
blocked. See [source preparation](locked-source-fetch.md).

## Portable static-input transfer — November 29

`inputs-export` and `inputs-import` now provide explicit local file-cache handoff,
manifest-digest checks, signature-required copies, final static audit and optional
retention. Preview is the default; incomplete exports lack completion manifests.
Locked evaluation sources can be transferred as a separate source-pin metadata
bundle. Host tests and a tiny real local-cache/empty-store fixture passed. Full-size
media, signed ordinary-output acceptance, GC/reboot and actual offline builds remain
untested. A real local-cache check rejected an unsigned ordinary output. See
[portable inputs](portable-inputs.md).

## Manual Starlink terminal status probe — November 29

The network tools now package `crt-probe-starlink`, an explicit preview-by-default
local gRPC status query with time/output limits and filtered metrics. It offers
no terminal controls, route changes or automatic polling. Host tests and cached
package evaluation do not confirm our terminal schema or reachability. Native
packaging, model/firmware/route checks and the collector/card remain pending. See
[Starlink probe](starlink-status-probe.md).

## Read-only artifact inventory — November 29

`cleanup-audit` now inventories recognized project artifacts under explicit
roots, with bounded metadata-only sizing and explicit keep labels. It follows no
result links into the store, makes no Docker/Nix calls and authorizes no deletion.
Host tests and a local reports scan passed; PC inventory, protected release/input
verification and actual reviewed removal remain pending. See
[artifact inventory](artifact-cleanup-audit.md).

## Optional Starlink terminal collector/card — November 29

Read-only terminal collection now runs in an optional isolated service with
explicit private IPv4 /32 egress, cached same-origin API and matching Network
card. Disabled mode starts no terminal traffic. Failed/stale reads hide metrics;
WAN probes and local controls remain separate. Host, cached Nix and mocked
browser checks passed. Native/Linux and actual terminal/schema/route acceptance
remain pending. See [monitoring guide](starlink-status-probe.md).

## Manual standard SNMP Omada probe — November 29

An inventory-bound, preview-by-default SNMPv2c GET probe now reads standard system
information and explicitly selected IF-MIB indexes, with strict response checks
and private runtime community files. No SET, PoE action, route/configuration
change or automatic poll is implemented. Firmware/revision support and physical
index mappings remain unknown. Host tests and cached Linux packaging evaluate;
no real device/native package validation occurred. See [SNMP probe](omada-snmp-probe.md).

## Optional standard SNMP monitoring — November 29

Enabled inventory entries now have independent background standard-SNMP GET
collection, cached device API status and read-only interface tables on existing
Network cards. Default inventory stays disabled. API reads cannot query SNMP or
refresh stale timestamps; Omada is excluded from the power-write path. Host,
UI/build/lint, cached Nix and mocked browser checks passed. Actual hardware support
and vendor PoE/radio integration remain separate. See [monitoring](omada-snmp-monitoring.md).

## Optional EcoFlow output-bank/time readings — November 29

The existing quota read now filters optional AC/12V output watts/enabled flags
and a bounded device time estimate. Collector/card preserve unknown versus
reported disabled/zero and clear fields on stale/failure/offline. This adds no
cloud request or controls. Host, UI/build/lint, cached Nix and mocked browser
checks passed; model-specific support/meaning remains unverified. See
[EcoFlow readings](ecoflow-enrollment.md).

## Standalone Omada camera PoE and radio profile path

Standalone direct-IP management is confirmed. A conditional Power Ethernet MIB
read/SET/read-back path now spans transport, camera-only authenticated API,
mapping-bound confirmation UI and unknown-outcome handling. Bridge radio
profiles/readings are configurable without default/guessed OIDs. No controller
or firmware changes are made. Actual ES205GP PSE support is unverified and an
EAP215-specific radio mapping remains unfinished. See
[standalone integration](standalone-omada-controls.md).
