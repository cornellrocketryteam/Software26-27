# Combined return-to-hardware handoff

This is one ordered handoff for the source candidate, not evidence of deployment.
The accompanying Git bundle contains source/history and this guide. It contains
**no Linux images, complete offline input closure, runtime credentials or private
keys**. Native build inputs must already be present on the mini PC or prepared
while internet is available. No new SD image is needed for the configured OSPI
board. Keep the working recovery SD and old accepted PC generation.

The first integrated target is Hybrid-test: SV1/SV2, PT1–PT4, LC1/LC2, BV, solenoid
QD and two igniters, all local. Normal Hybrid uses its separate target and FSW
ownership; test it afterwards. Liquid stays on its current mapping.

For this hardware session use the [integrated coverage and exclusions](integrated-hardware-test.md)
alongside the transfer/build/deploy sequence below. Starlink/EcoFlow activation and
Liquid changes are excluded; optional device commissioning does not block core local operation.

## 1. Transfer and verify source — Mac / USB

Prepare a fresh handoff on the **Mac**, from the committed `kaleb_branch` checkout:

```sh
mkdir -p reports
python3 scripts/prepare-return-handoff.py --output "reports/return-handoff-$(git rev-parse --short HEAD)"
```

The output directory must not exist. Preparation does not build, flash, switch
branches, pull or push. It captures the current commit, uses the guide from that
commit, verifies a standalone bundle clone, and writes SHA256 checksums. Dirty
and untracked files are excluded even when the working checkout has local plans.
Full committed branch history is included; this is not a history-sanitization
tool. The bundle is source transport, not an offline build cache. Keep runtime
credentials and private keys outside Git. If preparation fails, its partial new
directory is removed; an existing handoff is never overwritten.

Copy the complete `return-handoff-<revision>` directory to the PC as
`~/return-handoff`. On the **mini PC**, logged in as `ground-admin`:

Older PC generations may not expose Git/Python on PATH even though their
`crt-platform` closure contains them. The new candidate installs both. Before
cloning on an older generation, reuse only already-installed closure tools:

```sh
store_closure=$(nix-store --query --requisites /run/current-system)
for tool in git python3; do
  if ! command -v "$tool" >/dev/null; then
    for store_path in $store_closure; do
      if [ -x "$store_path/bin/$tool" ]; then
        export PATH="$store_path/bin:$PATH"
        break
      fi
    done
  fi
  command -v "$tool"
done
```

Stop if either tool is still absent; do not use a registry-based `nix shell` on
the isolated LAN. No package is downloaded or built by the block above.
Then:

```sh
cd ~/return-handoff
sha256sum -c SHA256SUMS
git clone --branch kaleb_branch source.bundle "$HOME/ground-platform-return"
cd "$HOME/ground-platform-return"
test "$(git rev-parse HEAD)" = "$(cat "$HOME/return-handoff/SOURCE_REVISION")"
git status --short
```

Use a new checkout directory. Stop at any failed command. The tree should be
clean before enrollment. The bundle avoids Apple tar metadata and preserves the
exact Git revision. Do not use older maintenance/Grafana archives for this update.

## 2. Baseline and SSH — mini PC, then trusted Mac/serial

First check that the current PC still has working displays, cameras, telemetry
and SSH. Record and retain the current system before changing it:

```sh
readlink -f /run/current-system
readlink -f /nix/var/nix/profiles/system
nix-store --add-root "$PWD/accepted-pc-root" --indirect --realise "$(readlink -f /run/current-system)"
sudo test -s /var/lib/ground-station/cache-signing/cache.sec
sudo cat /var/lib/ground-station/cache-signing/cache.pub
sudo crt-check-cache-reads
```

Retain the printed public identity and probe output. Do not regenerate a missing
signing identity or reinitialize camera/database secrets. This handoff targets the
previously accepted cache-only site: if you have since enabled custom worker or
publication modules, preserve those site modules in the build target below rather
than replacing them with the stock cache profile.

Prepare the independently verified board ED25519 **public** host key as
`~/fill-station-host.pub`; match the live board against the trusted Mac/serial
fingerprint. Never copy its private host key. Then on the PC:

```sh
./scripts/platform deploy-ssh-init --host-key "$HOME/fill-station-host.pub" --dry-run
./scripts/platform deploy-ssh-init --host-key "$HOME/fill-station-host.pub"
```

Append only the generated PC public key to the board-only source file:

```sh
key=$(cat "$HOME/.ssh/fill-station-deploy_ed25519.pub")
file=nix/mixos-modules/fill-station-base/deployment_authorized_keys
grep -Fqx -- "$key" "$file" || printf '%s\n' "$key" >> "$file"
git diff -- "$file" > "$HOME/return-handoff/deployment-public-key.patch"
```

This intentional public-key patch makes the checkout dirty; retain it beside the
revision record. Do not add the deployment key to `authorized_keys`: that is the
shared contributor/admin file. Private keys remain on their originating machine.
The new key is not enrolled in the currently running board yet. The first FIT
update uses existing trusted Mac access; subsequent ones can use the PC alone.
If initialization reports an alias/key/pin conflict, inspect it rather than
replacing identities or disabling host checking.

## 3. Build on the mini PC — no activation yet

Keep compilation in an intentional maintenance window, separate from actuation.
Normal worker admission may still be disabled: that is a separate acceptance gate.
Before evaluation, run `./scripts/platform flake-inputs --lock-file flake.lock`.
Retain the complete present locked-source set with `--pin` (preview with
`--pin --dry-run`). Missing sources need explicit online preparation or an
approved prepared-source transfer; no download happens in the check. Follow
[locked source retention](locked-flake-sources.md) and retain the matching Git
bundle/lock file. This complements, rather than replaces, recipe-input pins.

Then evaluate the exact recipes without compilation:

```sh
pc_drv=$(nix --extra-experimental-features 'nix-command flakes' eval --offline --raw '.#nixosConfigurations.ground-station-um560-cache.config.system.build.toplevel.drvPath')
board_drv=$(nix --extra-experimental-features 'nix-command flakes' eval --offline --raw '.#mixosBuildConfigurations.x86_64-linux.fill-station-hybrid-test.config.system.build.ospiImage.drvPath')
printf '%s\n' "$pc_drv" "$board_drv" > "$HOME/return-handoff/recipes.txt"
```

Both variables must be nonempty `/nix/store/*.drv` paths. Before compiling, run
`./scripts/platform offline-audit --drv "$pc_drv"` and the same command for
`"$board_drv"` separately. Read the [audit report policy](offline-input-audit.md):
exit 2 reports missing/unverifiable static inputs; exit 0 still does not prove a
successful offline build or retain inputs against GC. If the audit passes, use
`./scripts/platform offline-pin --drv "$pc_drv" --dry-run` and then the same
command without `--dry-run`; repeat for `"$board_drv"`. Keep each returned receipt
and root in stable state storage. See [input pinning](offline-input-pins.md): this
retains checked local inputs without realization, not a successful build result. The full static inventory is conservative: missing transitive fetch sources can
still be unnecessary when their downstream outputs are already built. An explicit
local-store offline bootstrap below may be attempted to establish the actual
artifact result; an audit exit 2 is not permission to claim retained inputs or a
complete offline rebuild. If that build needs absent inputs, stop before
activation and prepare/transfer them from an online machine. The source
bundle alone cannot repair missing dependencies. Do not mark the worker validated
or remove daemon admission controls to make a command pass.

For this one-time update, the following is the previously used administrative
**local-store bootstrap**, scoped to these recipes, one job/three cores/6 GiB.
It does not use or enable the normal daemon/remote worker. It clears the hook only
for the explicit local-store invocation, not globally:

```sh
sudo -H systemd-run --scope -p MemoryMax=6G -p MemorySwapMax=0 -p CPUQuota=300% \
  "$(command -v nix)" --extra-experimental-features nix-command build --store local "$pc_drv^*" \
  --offline --option pre-build-hook '' --option substitute false --option substituters '' \
  --option builders '' --max-jobs 1 --cores 3 --out-link "$PWD/result-pc" -L

sudo -H systemd-run --scope -p MemoryMax=6G -p MemorySwapMax=0 -p CPUQuota=300% \
  "$(command -v nix)" --extra-experimental-features nix-command build --store local "$board_drv^*" \
  --offline --option pre-build-hook '' --option substitute false --option substituters '' \
  --option builders '' --max-jobs 1 --cores 3 --out-link "$PWD/result-board" -L

(cd result-board && sha256sum -c SHA256SUMS)
readlink -f result-pc
readlink -f result-board
```

Run each command only after the previous succeeds. This bootstrap produces raw
OSPI files, **not** a platform release manifest or worker/cache publication receipt.
If the normal worker is already admitted, the alternative normal path is
`./scripts/platform build fill-station --vehicle hybrid-test --artifact ospi --build-platform x86_64-linux --builder station`.
Use its real returned manifest for CLI deployment; never invent one for raw files.

## 4. Test-activate the PC first — mini PC

```sh
sudo ./result-pc/bin/switch-to-configuration test
systemctl --failed
systemctl is-active docker-ground-timescaledb docker-ground-emqx docker-ground-grafana
systemctl status ground-telemetry-database --no-pager
sudo crt-check-cache-reads
```

Wait for database/broker reconciliation to succeed. This installs migrations
001–006 and the descriptor/rules before the new producer. If migration or broker
setup fails, stop before flashing. Existing data and signing/camera/database
credentials remain; this is not a reinstall. The activation can restart services
and displays. Use SSH or Ctrl+Alt+F2 to continue; `sudo systemctl start greetd` brings
the operator session up if it is inactive. Retain the old boot default for now.

## 5. First board update — trusted Mac, then mini PC

Copy the complete six-file `result-board` directory to the Mac, for example:

```sh
scp -r ground-admin@192.168.1.206:~/ground-platform-return/result-board ./candidate-ospi
(cd candidate-ospi && shasum -a 256 -c SHA256SUMS)
bash tools/flash-ospi.sh root@192.168.1.106 fit ./candidate-ospi
```

Run the last command from the trusted matching source checkout on the Mac. Use
FIT-only, not `all`; do not alter boot switches, DATA, bootloader/environment or SD
layout. The flash script checks transfer and read-back. Reboot explicitly when
the fixture is ready, using serial or the existing trusted Mac SSH connection.
Then test on the PC, without a forwarded agent:

```sh
ssh -o IdentityAgent=none fillstation-deploy true
```

Repeat after another board reboot. If the new key is absent/rejected, inspect
`/etc/dropbear/authorized_keys` via trusted access: an old DATA overlay may mask
updated lower-layer keys. Preserve existing contributor keys and host pins; do
not erase DATA or copy a private key as a workaround.

## 6. One integrated functional test

- Confirm Ethernet `.106` reaches the PC, Commanding reports `hybrid-test`, and
  telemetry advances. Check the publisher's logged session ID and choose it in
  **Hybrid-test (local only)** from standard Grafana. Both dashboards stay explicit
  about session choice; CSV has a different logger session.
- Check PT1–PT4, LC1, LC2 raw/voltage and validity. Verify IG1/IG2 output intent and
  continuity independently, plus QD release intent/continuity. Unavailable must
  differ from a valid false/zero; none of these prove ignition or mechanical QD
  position. Check a fresh CSV header/row count and schema 4, including LC2_Scaled.
- With the operator's test loads/plumbing made ready, test manual SV1/SV2, BV,
  MAV and QD through the unchanged confirmations. Use safe electrical fixtures
  for igniter output/continuity checks. No script in this handoff auto-actuates.
- Check no FSW controls/streams are present in Hybrid-test. Later repeat normal
  Hybrid with its own image/view and actual FSW; disconnect should make remote
  data unavailable while local data continues.
- Reboot both systems, check persistent SSH, live telemetry/video, two monitors
  and one-monitor fallback. With WAN absent, test local operation and LAN time;
  LAN clock agreement is not externally verified UTC.
- Verify the actual CSV mount/free space/retention before relying on recordings.
  The pinned MixOS init binds `/state/var` onto `/var`; the new logger checks that
  mapping and stops rather than silently recording to tmpfs. Verify a short CSV
  remains after reboot. DATA needs 32 MiB/128 inodes in reserve and each recording
  stops at 128 MiB; there is no automatic pruning/rotation or UI recording alarm.
  See [recording limits](../../fill-station/docs/CSV_LOGGING.md). Test low-space
  behavior only on a disposable fixture, never by filling the production card.

Keep this read-only signed-cache check for the newly built artifact, if desired:
on the PC sign that exact output recursively with the existing root-owned key,
then fetch through `/cache/` on the Mac with require-sigs and the already verified
public key, and check SHA256SUMS as in [cache acceptance](mac-station-cache.md).
That proves signed reading of this output, not the normal publication/worker path.

## 7. Commit the tested PC generation to boot, then cleanup

Only after the integrated checks pass:

```sh
candidate=$(readlink -f result-pc)
sudo nix-env --profile /nix/var/nix/profiles/system --set "$candidate"
sudo "$candidate/bin/switch-to-configuration" boot
```

Reboot explicitly and verify the same current-system path and displays. Preserve
one known-good PC generation, board recovery SD/FIT, source bundle, public-key
patch and checksums. No broad generation/cache/data cleanup until this is accepted.
If PC test activation fails, test-switch back with
`sudo ./accepted-pc-root/bin/switch-to-configuration test`.
Board FIT rollback requires a separately verified known-good image and trusted
access/recovery; it is not automatic A/B rollback.

The independent remaining gates are real worker/publication-account enrollment,
normal daemon containment/admission, interrupted-transfer/GC/outage acceptance
and network-device integrations. See [worker enrollment](worker-cache-enrollment.md)
and the cumulative [return checklist](ground-station-return-testing.md). This
handoff does not silently enable worker/admin roles or mark those gates passed.


## Optional read-only network evidence after acceptance

On the updated PC run `crt-inspect-omada` to review its plan, then
`crt-inspect-omada --probe` to collect the fixed-inventory endpoint report. Follow
[Omada inspection](omada-inspection.md) for firmware and metrics collection.
This does not enable any device controls or establish authenticated identity.


## Operating pressure chart check

Hybrid/Hybrid-test pressure charts now use qualified source time, with separate
clock-generation series; latest cards remain sequence-based. Verify actual legend,
null handling, clock/range selection and delayed-packet fixtures using the
[source-time chart checklist](source-time-charts.md). Default FillOps stays
arrival-based; a blank source-time chart can mean an unqualified board clock.


## Optional staged telemetry-rate acceptance

The combined candidate keeps 10 Hz by default and includes publisher window
measurements. Collect a baseline first, then use separate recorded configurations
for 20/25/50 Hz only in approved test windows. Follow
[telemetry-rate acceptance](telemetry-rate-testing.md); local queue acceptance
is not delivered throughput, and actual 50 Hz remains unvalidated.


For each rate stage, collect the explicit-session
[receiver throughput report](telemetry-throughput-report.md) alongside publisher
window logs. Local queue acceptance and stored receipt rate are separate evidence;
internal gaps are not proof of transport loss.


## Optional Shelly UI acceptance after device identification

Default unknown-address plugs must remain disabled. Once physical addresses/load
mapping are supplied, follow [manual Shelly acceptance](shelly-controls.md):
status first, then explicit per-device write opt-in and private authorization.
No power request is automatic; Omada controls require independently verified capabilities and mappings.


## Optional cache-only preparation for missing inputs

If static audit reports missing non-derivation paths and an independently
prepared approved cache contains them, use the explicit
[cache-only preparation workflow](offline-cache-preparation.md), preview first.
It cannot repair absent metadata/locked evaluation inputs or invent fetch results
not in that cache. Do not treat an incomplete report as offline readiness.


## Optional WAN observations

Default WAN collection stays disabled. After selecting explicit approved targets,
use [WAN probe acceptance](wan-probes.md) to check TCP observations and local
operation with WAN absent. This does not add Starlink-specific metrics or controls.

## Optional EcoFlow read-only monitoring

Leave `groundStation.ecoflow.enable` at its false default until developer-account
and serial enrollment succeed. The Network card will show monitoring not
configured. Later follow [EcoFlow enrollment](ecoflow-enrollment.md) for the
private runtime credential file, explicit US/EU region and enablement. Conditional EcoFlow AC controls remain disabled pending enrollment and command-semantics verification. Test WAN loss/recovery and reboot separately from
commanding; cloud receipt is not proof of device sample freshness.

## Online source preparation for later offline builds

Before disconnecting the mini PC from internet, see
[locked-source fetch](locked-source-fetch.md). Preview `./scripts/platform
flake-fetch --lock-file flake.lock`, then explicitly run with `--execute --pin`
and inspect the receipt. This prepares locked GitHub source trees only; continue
the existing static dependency/cache checks and actual offline build gate.

## Portable prepared inputs for the offline PC

The Git source bundle alone does not carry the Nix inputs. Use
[portable input transfer](portable-inputs.md) to export audited target inputs and
locked-source metadata as separate local file caches. Record manifest digests on
the source machine, copy full directories to USB, and import explicitly on the PC
with intended public signing keys. Require prepared/retained receipts, then run
the actual offline evaluation/build gate. These imports do not activate any system.

## Optional Starlink terminal status check

After native package activation, use the [manual status probe](starlink-status-probe.md)
only when the terminal management route is ready. Preview makes no request;
`--execute` sends a fixed read-only status query. Record model/firmware and compare
filtered readings before any automatic terminal adapter is enabled. Generic WAN
checks remain independent and no terminal controls are included.

## Prepare a reviewed cleanup list

Use [artifact cleanup inventory](artifact-cleanup-audit.md) to collect a bounded,
metadata-only PC report with explicit current/recovery keep paths. All results
remain unapproved for removal. Complete persistence/retention/offline acceptance
and classify input caches/pending outputs before any later deletion or GC.

## Backlog versus acceptance

The [active implementation backlog](implementation-backlog.md) lists only work
that still needs code/capability decisions. Optional Starlink terminal collection/card is now implemented, default off;
Omada API and EcoFlow bank control require
capability evidence, and Liquid views require physical mappings. This handoff
retains testing for implemented work separately; a pending test is not a new
implementation task. Safari camera work remains excluded.

## Optional Starlink collector activation

After the manual terminal probe passes, follow the collector section of
[Starlink monitoring](starlink-status-probe.md) to explicitly configure its private
address and enable the separate service. Compare card readings, test terminal
route loss/recovery and reboot persistence while local telemetry/commanding
remain available. Without enablement, the card reports not configured and no
terminal queries run. Actual terminal and native package acceptance are pending.

## Optional Omada SNMP capability check

After recording actual model/revision/firmware, use the
[manual standard SNMP probe](omada-snmp-probe.md) only if a supported read-only
community is configured. Preview makes no request; explicit execution performs
one standard GET. It does not configure SNMP, upgrade firmware or enable PoE
writes. Record verified interface mappings for the later management adapter.

## Optional standard-SNMP Omada cards

After supported firmware/community/index checks, the
[cached SNMP adapter](omada-snmp-monitoring.md) can be enabled per inventory device.
Validate first with `--check-config`, then use normal PC activation. Default
entries remain disabled. System/interface readings are distinct from recorded
physical wiring and do not enable PoE or bridge-radio controls.

## EcoFlow optional bank/time comparison

The read-only [EcoFlow card](ecoflow-enrollment.md) now also shows supported
AC/12V output watts, reported enabled flags and a device time estimate from the
same quota response. Compare with the actual app after enrollment; missing fields
remain unknown. AC control remains gated; runtime units are not established and no minutes estimate is displayed. Test offline/stale clearing with the existing cloud-read acceptance.

## Integrated standalone Omada commissioning

The [standalone guide](standalone-omada-controls.md) covers the full conditional
PSE read/camera-control path and bridge radio profile fields. Do not install a
controller or blindly update firmware. Prove read-only PSE support and physical
mapping first; enable a single camera only after that. The candidate performs
one fixed SET with read-back, protects infrastructure and never replays unknown
commands. Actual ES205GP capability and EAP215-specific radio mapping are not
verified; unsupported objects remain disabled and may need a separate web adapter.

## Latest source-only consolidation

The combined source includes the optional standalone Omada camera-PoE and radio
profile paths, Starlink monitoring, and conditional EcoFlow shared-AC controls.
All need their documented configuration/capability checks before activation;
no new device control is enabled by generating or copying this bundle. Preserve
Liquid's existing UI and mappings. Use the Hybrid-test target above for the first
combined deployment; monitor and camera behavior remain as previously designed.

The host platform suite also contains `test_cameras_serving.py`, a standalone
Nix integration entry point that requires generated `NGINX_CONFIG` and nginx.
Plain unittest discovery cannot validate that entry point. Run it through
`tests/platform/test_cameras_serving.nix` in the supported Nix test environment;
do not invent an nginx config to make discovery pass. Native Linux package/image
builds, that camera integration check, and the actual mini-PC/board activation
remain separate from source-bundle verification.
