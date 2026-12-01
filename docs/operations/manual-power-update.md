# Offline update: manual LAN power without PIN/token

Source 4be1fde removes the token/PIN requirement from network-device manual power
controls. It also immediately refreshes status after every command, cancels old
polls, and offers Refresh status. Existing confirmations, configured loads,
protected bridge/AP ports, bounded requests/readback and no automatic replay remain.
The old master-token/PIN files are not changed; older accepted generations still
use them on rollback. No heater or switch was actuated during build/package tests.

The earlier immediate-repeat regression reproduced a disabled button before the
next periodic poll. The revised browser test requires it to recover within 1.2 s.
The operator's indefinitely disabled state has not been reproduced on hardware;
verify the new UI and report any remaining disabled state. Never represent host
or mocked tests as proof of physical acceptance.

## Transfer from Mac over the existing isolated LAN

The incremental folder requires the already imported ce288b5 PC closure. It contains
all cache metadata but only payloads new to that baseline. A separate complete
package is retained on the Mac if the baseline was removed. No internet or repo
checkout is needed on the PC. The incremental importer must not be used for a
fresh install or copied into a generic complete-cache collection without its base.

On the Mac, connected to the LAN where SSH .206 works:

```sh
scp -r /Users/ronit/Software26-27/reports/pc-manual-update-4be1fde \
  ground-admin@192.168.1.206:~/
ssh ground-admin@192.168.1.206
```

Use scp -O -r only if the PC reports SFTP unavailable. Copy to a new directory;
do not merge with an older candidate. On the PC:

```sh
cd ~/pc-manual-update-4be1fde
```

First authenticate SHA256SUMS using the SHA256 supplied separately in chat, then:

```sh
sha256sum -c SHA256SUMS
base=$(cat REQUIRED_BASE_SYSTEM)
nix-store --query --requisites "$base" >/dev/null
```

Stop if any checksum/base check fails and send the error. A missing base requires
the complete transfer rather than a network download. Then import and precheck:

```sh
sudo -H "$(command -v nix)" --extra-experimental-features nix-command copy \
  --offline --from "file://$PWD/cache" --option require-sigs true \
  --option extra-trusted-public-keys "$(cat cache-public-key.txt)" "$(cat PC_SYSTEM)"
bash precheck.sh
```

Expected: valid true, operatorAuthorizationRequired false, mapped power writes
enabled and both bridge IDs. No PIN setup/token entry is required. These commands
make no power requests and do not activate or restart the running system. The
precheck uses the exact candidate Nix-store inventory and systemd-delivered bridge
credentials, so private-home access is not involved.

## Test activation after a passing precheck

This may interrupt SSH, services and monitors. Stop physical tests and have local
keyboard/monitor access. Use the charger fixture, not tank heaters, for initial
switching acceptance. Retain the currently working generation:

```sh
accepted=$(readlink -f /run/current-system)
printf '%s\n' "$accepted" > ACCEPTED_PC_SYSTEM
recovery_root="/var/lib/ground-station/recovery/accepted-$(date +%Y%m%d-%H%M%S)"
sudo mkdir -p /var/lib/ground-station/recovery
sudo nix-store --realise "$accepted" --add-root "$recovery_root"
pc=$(cat PC_SYSTEM)
sudo "$pc/bin/switch-to-configuration" test
```

Wait for completion. If disconnected, wait about a minute, reconnect with
ssh ground-admin@192.168.1.206, then cd ~/pc-manual-update-4be1fde and run:

```sh
systemctl is-active ground-network-devices nginx greetd
systemctl --failed --no-pager
curl --fail --max-time 10 http://127.0.0.1:8080/network-api/v1/devices
```

Require three active lines, zero failed units, operatorAuthorizationRequired false,
and fresh bridge/plug readings. Hard-reload the Network page (Cmd+Shift+R on Mac;
Ctrl+Shift+R in a conventional local browser). It should have no heater PIN/unlock/
lock fields. Test Cancel, then confirmed On/Off repeatedly without reloading or
unlocking. Each confirmed command must restore eligible controls after a fresh
read. Verify physical charging and relay/power readings; finish outputs Off.
Refresh status is read-only and must never resend an old power request.
Check Grafana, cameras and Commanding still load. Leave switch commissioning and
cloud features unchanged. Do not persist until this candidate is accepted.

If the kiosk still shows old assets, sudo systemctl restart greetd restarts the
local displays; it should not restart SSH, but it closes the graphical session.

## Revert without editing credentials

```sh
cd ~/pc-manual-update-4be1fde
sudo "$(cat ACCEPTED_PC_SYSTEM)/bin/switch-to-configuration" test
```

This may interrupt SSH again. The previous PIN-enabled system's private files
remain unchanged. Test activation alone does not change the selected boot
version. A reboot selects the configured boot generation if console and SSH are
both unavailable. No database/container deletion or switch/AP power change is
part of this update.
