# Verified bridge SNMP and offline PC handoff

The operator verified SNMPv2c reads on .101 and .109 on November 30. Both return
sysObjectID 1.3.6.1.4.1.11863.3.2.10, seven/eight interfaces respectively.
Indexes 1–7 are lo, eth0, br0, wifi0, wifi1, ath0, bkhap1; .109 adds sta1 at 8.
wifi0 reports down; the other interfaces report up. ifHighSpeed is unavailable
on every interface. These are collected observations, not physical-port or RSSI
mapping. Do not interpret Linux 3.3.8 from sysDescr as the installed firmware
version. Preserve the recorded 1.0.5 Build 20250722 firmware metadata.

The public site module enables only the two verified bridge read adapters. It
retains the three identified heater configurations. No bridge radio OIDs are
configured: RSSI/SNR/rates remain unavailable. No switch write adapter is enabled.
Secrets stay in /var/lib/ground-station/network-devices/credentials.json. The
runtime preparation helper merges the existing owner-only community file into
that document, preserves unrelated credentials and an existing operator token,
and creates a token only if absent. It prints no secrets and makes no device calls.

## USB transfer on the offline PC

Copy the entire pc-bridges-compiled-4213d66 directory to a USB using Finder on
the Mac, eject it, and connect it to the PC. The previous observed USB was sda1;
verify that it is still the USB before mounting. Never choose nvme0n1.

```sh
lsblk -o NAME,SIZE,FSTYPE,LABEL,MOUNTPOINTS
sudo mkdir -p /mnt/transfer-usb
sudo mount -o ro /dev/sda1 /mnt/transfer-usb
ls /mnt/transfer-usb
cp -r /mnt/transfer-usb/pc-bridges-compiled-4213d66 "$HOME/"
sudo umount /mnt/transfer-usb
cd ~/pc-bridges-compiled-4213d66
sha256sum manifest.json
sha256sum -c SHA256SUMS
```

Compare the manifest hash with the separately supplied chat value. All checksums
must pass. If the directory already exists, use a new destination rather than
mixing files. If the USB is already mounted, use its reported mount point instead.

## Import and prepare without changing the running system

```sh
sudo -H "$(command -v nix)" --extra-experimental-features nix-command copy \
  --offline --from "file://$PWD/cache" --option require-sigs true \
  --option extra-trusted-public-keys "$(cat cache-public-key.txt)" "$(cat PC_SYSTEM)"
pc=$(cat PC_SYSTEM)
sudo "$pc/sw/bin/python3" prepare-network-runtime.py \
  --community-file "$HOME/omada-snmp.json" \
  --destination /var/lib/ground-station/network-devices/credentials.json
sudo "$pc/sw/bin/crt-network-devices" --inventory "$PWD/site/network-inventory.json" \
  --credentials-file /var/lib/ground-station/network-devices/credentials.json --check-config
```

Expected: prepared true, valid true, and omadaSnmpDeviceIds ground-bridge and
fill-bridge. These steps do not actuate any heater or start the new service.
Existing malformed credentials cause refusal; report the error, do not delete them.

## Retain recovery and test-activate

Use an administrative terminal, with physical testing stopped. This can restart
displays/services; use a second terminal or SSH for the status checks.

```sh
accepted=$(readlink -f /run/current-system)
recovery_root="/var/lib/ground-station/recovery/accepted-$(date +%Y%m%d-%H%M%S)"
sudo mkdir -p /var/lib/ground-station/recovery
sudo nix-store --realise "$accepted" --add-root "$recovery_root"
printf '%s\n' "$accepted" > ACCEPTED_PC_SYSTEM
pc=$(cat PC_SYSTEM)
sudo "$pc/bin/switch-to-configuration" test
systemctl is-active ground-network-devices nginx greetd
curl --fail --max-time 10 http://127.0.0.1:8080/network-api/v1/devices
```

Open the Network page: both bridges should have fresh system/interface data,
three plugs should show relay/meter readings, and bridge/AP power controls must
remain unavailable. Unknown speeds/RSSI remain unavailable. Confirm Grafana,
cameras and Commanding still load; do not actuate just to validate this update.
Report failed services and their logs before any persistence change.

If the screen does not return, try sudo systemctl restart greetd from the other
terminal. To revert this test activation:

```sh
sudo "$(cat ACCEPTED_PC_SYSTEM)/bin/switch-to-configuration" test
```

Test activation alone does not change the selected boot generation. Persist the
candidate only after acceptance using the combined-return-handoff procedure.
The private files and accepted recovery root remain retained either way.

This compiled transfer contains a runtime closure, not all offline rebuild inputs.
Its source bundle is revision 4213d66 plus the included, hashed public site module.
Board flashing remains a separate step after the board build and FIT checks pass.


## December 1: systemd credential compatibility correction

The first hardware test rejected the systemd-delivered credential: the process
ran as UID 61816, while the readable credential was owned by root/root with mode
0440. JSON parsing succeeded; the loader's same-UID/owner-only check was the cause.
The corrected loader permits root-owned 0400/0440 credentials only for the exact
`devices` file in the current `/run/credentials/<unit>` directory identified by
CREDENTIALS_DIRECTORY. Ordinary files retain the same owner-only checks. Symlinks,
FIFOs, other namespaces, other owners and world-readable/writable modes remain
rejected. Do not chmod the systemd credential or run the service as root to bypass
this bug. Test the corrected candidate with the transient DynamicUser check before
another system activation. No new credential generation or heater actuation is
needed. The original 4213d66 transfer remains a failed hardware candidate.

The accepted system path matched ACCEPTED_PC_SYSTEM after reboot and its database
unit completed successfully. This verifies recovery, not the failed candidate's
database migration path. Grafana/broker startup eventually recovered in the saved
candidate logs; a separate kiosk Live WebSocket origin mismatch is fixed in 5814b86.
Keep future database diagnostics separate from verbose Grafana logs.


## December 1: corrected candidate read-path acceptance

Operator test-activated the 0ac8aa2 bridge-site system. ground-network-devices,
nginx and greetd all reported active, and systemctl --failed reported zero units.
The API returned both bridges available with sampleState current and stale false,
and all three Shelly plugs available with fresh voltage/current/energy/power data.
The operator reports a phone/charger load registering approximately 25 W. This
confirms responsive metering, not calibrated measurement accuracy.

All plugs returned canSetOutput true, powerWritesConfigured true and
operatorAuthorizationRequired true; this does not establish a successful UI
power command. Operator-token entry and per-plug On/Off/cancel/read-back acceptance
remain pending. Switches remain inspection_pending with no power actions, while
bridge RSSI/rates remain unverified/unavailable. Boot-generation persistence and
post-reboot acceptance of this corrected candidate remain pending.
