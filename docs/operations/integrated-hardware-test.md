# Integrated hardware test: current candidate

Use one combined candidate, then investigate only failed parts. This is an
ordered end-to-end session, not a promise that uncommissioned devices or missing
build inputs will work. Source/host evidence is separate from physical acceptance.
Liquid is preserved. Safari camera work remains outside scope.

## What is and is not included now

**Core target:** UM560 persistent NixOS/services/kiosk plus Hybrid-test OSPI,
Ethernet, independent SSH, source-ordered telemetry/storage, manual Commanding,
profile Grafana/cameras, CSV schema 4 and recovered LC2 scaling.

**Commission when information is available:** the two Shelly plugs, switch
monitoring/camera PoE, `.108:1` board splitter power, and verified bridge metrics.
Unsupported SNMP objects stay unavailable. A successful core test does not mark
these integrations passed when their configuration/evidence is still missing.

**Hold until Wednesday:** Starlink terminal and EcoFlow cloud activation.
Leave `groundStation.starlink.enable = false`, `groundStation.ecoflow.enable = false`
and `groundStation.ecoflow.acControl.enable = false`. These do not block local
boot, cameras, telemetry, commanding or cache reads. EcoFlow's AC preserve-setting
sentinels remain unverified by the supplied official page; resolve them before
any AC command even after account approval. No USB-C switching is planned.

**Separate maintenance phase:** normal worker/publication-role enrollment,
containment, receipt/outage/retry and laptop fallback. They are included in this
session's coverage, but must not run compiler stress or intentional outages during
physical actuation. The cache-only PC target does not enable these roles.

## 0. Read-only baseline on the mini PC

These commands work over administrative SSH or its local terminal and do not
activate, flash, actuate or change boot settings:

```sh
date -u
readlink -f /run/current-system
readlink -f /nix/var/nix/profiles/system
ip -br address show lan0
df -h / /nix/store
systemctl --failed --no-pager
systemctl is-active docker-ground-timescaledb docker-ground-emqx docker-ground-grafana greetd
curl --fail --max-time 5 http://127.0.0.1:8080/station-config.json
```

Retain the output and note which displays/cameras currently work. A failed check
is baseline evidence, not a reason to reinstall. The PC is isolated from internet;
this Mac could not reach its SSH endpoint during candidate preparation.

## 1. Exact source, offline build, retained recovery, activation

Follow [combined handoff sections 1–5](combined-return-handoff.md). Use its newest
source bundle and a new checkout directory. Preserve signing/camera/database
credentials, known-host pins, the accepted PC generation and known-good recovery
SD/FIT. No DATA reformat, SD build, bootloader flash or switch-setting change.

Evaluate/build the real PC and Hybrid-test OSPI recipes on the mini PC, or transfer
their complete built closures from an admitted compatible Linux builder. The
Mac's source bundle is **not** a compiled release or complete offline input cache.
The PC's existing input store may differ from the Mac's. Keep the actual offline
build error and missing paths if it cannot build; prepare/import those exact
inputs using [portable transfers](portable-inputs.md), then retry the same recipe.
Do not enable global downloads, disable host checking, invent a release manifest
or mark worker validation passed as a workaround. Static audits are conservative;
a completed artifact build is the activation gate, and complete input retention
is a separate property. Do not attempt PC activation or flashing after a failed
build, missing output or failed SHA256 check.

If supplying device settings before the PC build, use a public site module to
extend `ground-station-um560-cache` (preserving that profile's cache provisioning),
set `groundStation.networkDevices.inventoryFile` to the complete reviewed
inventory and `credentialsFile` to its owner-only runtime path. Merge existing
private credentials rather than replacing them. Never place passwords, SNMP
communities, tokens or API secrets in the site module, inventory or Git.
The shipped inventory has all device writes disabled. Verify complete config with
`crt-network-devices --check-config` and the explicit inventory/credential file
arguments before activation; this command does not start polling or write power.

For a newly prepared network site, place a complete public `network-inventory.json`
and this module together under `~/ground-station-site/`. If an existing site module
has builder/publication enrollment, merge these settings into it instead of
replacing it:

```nix
{ ... }: {
  groundStation.networkDevices = {
    inventoryFile = ./network-inventory.json;
    credentialsFile = "/var/lib/ground-station/network-devices/credentials.json";
  };
  groundStation.starlink.enable = false;
  groundStation.ecoflow.enable = false;
  groundStation.ecoflow.acControl.enable = false;
}
```

After editing the existing private file on the PC (do not truncate an existing
file), validate explicitly:

```sh
sudo crt-network-devices --inventory "$HOME/ground-station-site/network-inventory.json" \
  --credentials-file /var/lib/ground-station/network-devices/credentials.json --check-config
```

Use the **new candidate's** network package if the old installed command predates
these fields. For this site build, replace only `pc_drv` in combined handoff step 3
with the following; the board recipe remains Hybrid-test:

```sh
export CRT_FIELD_SITE="$HOME/ground-station-site/site.nix"
pc_drv=$(nix --extra-experimental-features 'nix-command flakes' eval --offline --impure --raw --expr '
  let f = builtins.getFlake (toString ./.);
      site = builtins.toPath (builtins.getEnv "CRT_FIELD_SITE");
  in (f.nixosConfigurations.ground-station-um560-cache.extendModules {
    modules = [ site ];
  }).config.system.build.toplevel.drvPath')
```

Keep that site module/inventory with the candidate's source/config evidence.
Do not build the stock cache target and assume it includes a separate unimported
site file. Credentials are read at service start and are not baked into the image.
If optional commissioning is deferred, use the stock target and its disabled
inventory without adding a required missing credential file.

Test-activate the PC before deploying the board, allowing schema 001–006 and
broker descriptor/rules to converge. Finish board-only deployment-key enrollment
through trusted Mac/serial access, then verify `fillstation-deploy` works from the
PC without a forwarded agent. Only FIT is updated. Reboot remains explicit.

## 2. One integrated running-system pass

Record one row per item: **PASS**, **FAIL**, or **NOT RUN** with reason, source
revision/config, PC system path, board FIT checksum and source publisher session.
Do not turn an unavailable optional device into a passing check.

| Area | What to exercise | Evidence / expected result |
| --- | --- | --- |
| Identity and network | PC .206 on lan0; board .106 on eth0; DHCP reservations; Wi-Fi not required | Board MAC 28:b5:e8:e3:80:8f; normal wired reachability and no dependency on WAN |
| Independent SSH | Fresh Mac and PC sessions, agent forwarding disabled; board reboot | Contributor administration and PC-owned board deployment key both persist; pinned host identity unchanged |
| Profile/wiring | Commanding reports hybrid-test; use its explicit Grafana dashboard | 2 local SVs, 4 PTs, LC1/LC2, BV, solenoid QD, 2 igniters, local MAV; no FSW controls/stream |
| Manual commands | SV1/SV2 open/close, BV open/close, MAV open/close with operator-ready fixtures | Intended physical channel responds; read-back observed separately; cancel sends nothing; no automatic fill |
| QD | Deliberate release on the SV5 connector and de-energize | Energized means disconnect; Off does not mechanically reconnect it; intent/continuity are not position |
| Igniters | Explicit output and continuity checks on electrical test fixtures | IG1/IG2 independently identified; known false differs from unknown; no live ignition implied by continuity |
| Sensors | Exercise PT1–PT4 and the two load channels independently | PT range 0–1500 PSI; LC1 unchanged; LC2 CH2 uses raw*1.69661+75.37882; raw/voltage retained; no guessed force units |
| MQTT → database → Grafana | Observe advancing session/sequence and live views while manually commanding | No legacy/FSW data substituted; selected Hybrid-test session; valid zero remains zero, unavailable stays unavailable |
| Source time/order | Inspect qualified source time, generation, sample ages and sequence | Sequence orders frames within session; reboot creates new publisher session; LAN agreement is not verified UTC |
| Recording | Inspect current /var/log/fill-station CSV, schema/header and growing rows; retain a short file across reboot | Schema 4 has LC2_Scaled plus raw/voltage/validity, diagnostics and independent CSV time identity; file remains on DATA |
| Cameras and displays | All 3 feeds in Grafana, Commanding on second monitor; unplug one display | Feeds work in Chrome/PC kiosk; single display gets both tabs; navigation does not replace both tabs |
| Connection recovery | With test/recording stopped, interrupt board Ethernet, restore; reload/reconnect UI | Telemetry and Commanding reconnect; no repeated/cancelled actuator command is replayed; old values are not shown as current |
| Persistent boots | Reboot board, then PC, using explicit operator actions | SSH, telemetry/database, cameras and displays return; recordings and secret identities retained |
| WAN absent | Keep the test LAN isolated throughout | No boot or commanding dependency on internet; cloud cards report not configured |
| Cache signature reads | Existing `sudo crt-check-cache-reads`; sign/fetch exact candidate output with existing identity | Trusted reads succeed and bad/unrelated signatures fail; downloaded OSPI SHA256SUMS match |
| Throughput baseline | Record source session, publisher windows and 60-second receiver report at default 10 Hz | Queue acceptance versus stored receipts distinguished; no unsupported 50 Hz claim |

On the PC, this read-only database query is useful during the telemetry check:

```sh
sudo docker exec -i ground-timescaledb psql -X -U postgres -d telemetry -v ON_ERROR_STOP=1 <<'SQL'
BEGIN READ ONLY;
SET LOCAL statement_timeout = '5s';
SELECT time, source_metadata_version, operating_profile, source_identity_valid,
       publisher_session_hi, publisher_session_lo, publisher_sequence,
       source_unix_valid, source_event_time,
       load_cell_2_raw, load_cell_2_voltage, load_cell_2_valid
FROM telemetry_data WHERE unit_id = 0 ORDER BY time DESC LIMIT 5;
COMMIT;
SQL
```

This checks stored data, not every link's individual rate. For actual stored-rate
measurement use the exact publisher session and the commands in
[throughput report](telemetry-throughput-report.md). Do not inject reordered or
conflicting packets into the operational stream: duplicate/conflict/order
semantics are exercised in disposable SQL tests. Do not fill the production
DATA filesystem to test the CSV guard.

## 3. Local power and Omada commissioning in the same session

Get the information in the next section first. Enable only a proven interface
and mapping, then repeat observed state → explicit confirmation → action → fresh
read-back → physical recovery. Test one load at a time while the other subsystems
are running, outside the physical test, with important recordings exported before board power changes.

- Shelly: verify each actual IP, identity/component 0, attached load and RPC status.
  Add the two named loads to the complete inventory; keep bridge/network supplies
  permanently outside these actions. Use [Shelly steps](shelly-controls.md).
- Camera power: `.107` physical ports 1/2/3 only. Turn one camera off/on and confirm
  its video returns while the other cameras and telemetry continue. Admin Enable
  does not prove power delivery or successful video.
- Board power: `.108` physical port 1 only, through the confirmed compatible
  splitter. Verify PSE mapping; enable its explicit flags and write credentials.
  Use Off, observe telemetry/Commanding loss, then a separate confirmed On from
  the still-connected Network page. Check Ethernet/SSH/new publisher session and
  recording behavior after boot. No automatic timer or retry. See
  [board-port policy](standalone-omada-controls.md).
- Bridges: `.100:1` and `.107:4` must never offer power actions. Port 5 uplinks
  remain protected. Compare any verified radio values to each bridge's UI;
  unavailable vendor OIDs stay unknown. Do not use ping as RSSI/SNR.

## 4. Missing Omada information: collect now

For `.100`, `.107`, `.108`, `.101`, `.109`, open the device directly by IP using
your existing login. Record **model, hardware revision, region, full firmware
version/build** from Status/About or its label. Firmware “latest” alone is not
a version. Record whether Management/System offers **SNMP**, supported versions,
and whether it offers separate read-only/read-write access and a MIB download.
Do not change firmware, reset, adopt into a controller or alter bridge settings.

For each bridge, inspect **Bridge Network → Bridge APs List → Align** if present.
Record the current RSSI labels/units for each end and antenna chain, and any
RX/TX rate, association/peer and SNR/noise labels. Report absent fields as absent.
A screenshot of those values is fine; exclude credentials/cookies.

For the switches, record the PoE management table's physical port numbers and
whether individual PoE Enable/Disable controls exist. Confirm the actual cables:
`.107:1/2/3` cameras, `.107:4` client bridge, `.108:1` board splitter, and `.100:1`
ground bridge. Do not toggle either bridge to discover the wiring.

If an existing compatible read-only SNMPv2c community is configured, create its
owner-only file as in [SNMP probe](omada-snmp-probe.md). After installing the new
tools, run the fixed inventory's read-only probes, using each device's own file:

```sh
crt-probe-omada-snmp --device fill-poe-1 --credentials-file "$HOME/omada-snmp-read.json" --execute
crt-probe-omada-snmp --device fill-poe-2 --credentials-file "$HOME/omada-snmp-read.json" --execute
crt-probe-omada-snmp --device ground-bridge --credentials-file "$HOME/omada-snmp-read.json" --execute
crt-probe-omada-snmp --device fill-bridge --credentials-file "$HOME/omada-snmp-read.json" --execute
```

These GETs do not enable control. Return the sanitized results (system description,
object ID, interface count), never community strings. PSE group/index and physical
port must be independently mapped; example `1/1` is not automatically port 1.
If no SNMP mode/MIB is offered, report that and the exact firmware instead of
trying guessed login endpoints. See [standalone mapping](standalone-omada-controls.md).

## 5. Maintenance/build/cache and performance coverage

After the integrated field-services pass, use [worker enrollment](worker-cache-enrollment.md)
and [daemon validation](build-daemon-validation.md) for normal build-role acceptance.
Record current archive/worker IDs and role public keys; preserve existing site
configuration. Do not activate the cache-only profile over an already enrolled
custom site and silently remove its roles.

Verify independently: resource-limited normal-daemon compilation, worker-only and
publication-only SSH permissions, signed output publication and archive receipt,
client roots while publication is pending, interrupted transfer/resume with no
duplicate release, cache outage/local fallback and later explicit cache-sync.
Existing signed HTTP reads alone do not accept remote builds or ingestion.
Keep pending pins/receipts until durable receipt validation succeeds.

Then retain the 10 Hz candidate and perform separately identified 20/25/50 Hz
stages using [rate testing](telemetry-rate-testing.md). Observe publisher timings,
receiver report, board/PC resource use, commanding responsiveness, cameras and
CSV throughput. Repeated cached samples are not new sensor acquisition. Return
to the accepted 10 Hz image if any stage fails. This does not require a new SD.

## 6. Freeze the accepted generation; narrow only failed checks

After the core pass, use combined handoff section 7 to make the tested PC generation
the boot default and verify one final cold restart. Keep the previous accepted
PC generation, board FIT/recovery SD and matching checksums/source/config.
Prepare the [cleanup inventory](artifact-cleanup-audit.md); remove only reviewed
obsolete paths after retention/receipt checks. No broad Docker-volume pruning,
DATA deletion or automatic GC is part of this session.

If anything fails, stop dependent actions and keep that exact candidate:

| Symptom | First narrow check |
| --- | --- |
| Offline evaluation/build fails | Exact error and missing store/source paths; source/import receipt; do not flash |
| PC activation/service fails | Failed unit and its bounded journal; test-switch back to accepted PC generation if needed |
| UI disconnected | `/station-config.json` WebSocket URL, board .106:9000 reachability and explicit operating-profile report |
| Grafana empty but board connected | New publisher session selection, broker/rule status, actual database rows and validity |
| One sensor/control wrong | Effective profile, physical connector and availability/validity; preserve other mappings |
| Camera-only failure | Its IP/credentials/relay route and video recovery; leave shared bridge power alone |
| Board won't repower | `.108` remains reachable; exact PSE mapping and admin/detection state; no dependency on board SSH |
| Device action unknown | Fresh device status and physical load; no automatic resend |
| Cache/worker failure | Distinct role key/host pin, service admission and receipt; preserve retained outputs/pins |

Never label a source-only bundle, successful host fixture or earlier generation's
acceptance as proof that this entire new candidate is physically working.

## Build preparation fixes: source integrity and downloads

The TI firmware fetch keeps release 11.02.07 pinned to immutable commit
`b5f45f14e23b927f3ab1f4e00c58eacb47b01d31` in TI's official GitHub mirror.
Its sparse checkout retains `ti-sysfw`, `ti-dm`, `ti-connectivity` and Git's root
files. These cover the current bootloader and optional Wi-Fi consumers without
unrelated Radeon filename pairs that collide on a case-insensitive Mac Nix volume.
All 378 retained Git blobs/modes were checked against the official commit tree
before setting the sparse NAR hash. Do not accept the corrupted full-tree hash
as a workaround or change the release version to make the fetch pass.

Pinned telemetry archive downloads use three bounded Skopeo retries with a
five-second delay. Linux/amd64 selection, registry digests, archive hashes and
TLS verification are retained. The same fetch helper can prefetch those exact
archives natively on an online Mac, avoiding VM network-path timeouts before
building/copying the PC closure. Runtime image pulls remain disabled; these are
build-time downloads, not a field/WAN dependency.

The Mac native Linux builder can expose ncurses' case-hacked `l` directory to
initramfs assembly. The ground-station module copies the four required console
entries into a normal directory before assembly, accepting ordinary Linux paths
or the observed `l~nix~case~hack~1` fallback. Missing entries still fail the build.
The copied output does not retain links to Mac-specific paths; console support
remains enabled. See [the upstream report](https://github.com/NixOS/nixpkgs/issues/550124).
