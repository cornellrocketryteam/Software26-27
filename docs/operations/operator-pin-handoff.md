# Offline operator PIN update

This PC candidate is source ce288b5 plus the included public bridge/PIN site
module. It preserves the accepted system's long operator token and uses a
separate /var/lib/ground-station/network-devices/operator-pin.json file. No PIN
is embedded in the build, bundle, status API or logs. You choose six digits locally.

Confirmed hardware evidence before this update: shelly-plug-3 accepted an Off
request through the station API, returned HTTP 200 and confirmed readback; its
own GetStatus and physical charger observation agreed. The earlier browser
failure's exact cause is not established. PIN/browser tests are mocked until
this candidate is tested on the PC. No tank-heater thermal acceptance implied.

## 1. Copy from USB without internet

Copy the entire pc-pin-compiled-ce288b5 directory from the Mac to USB using Finder,
eject it, and plug it into the PC. Over SSH on the same LAN, verify the USB device:

```sh
lsblk -o NAME,SIZE,FSTYPE,LABEL,MOUNTPOINTS
```

Only if it is still sda1 (never nvme0n1), mount read-only and copy:

```sh
sudo mkdir -p /mnt/transfer-usb
sudo mount -o ro /dev/sda1 /mnt/transfer-usb
cp -r /mnt/transfer-usb/pc-pin-compiled-ce288b5 "$HOME/"
sudo umount /mnt/transfer-usb
cd ~/pc-pin-compiled-ce288b5
```

Use a new directory if one already exists rather than merging versions. If USB is
already mounted, use the reported mount point. Authenticate SHA256SUMS against the
SHA256 supplied separately in chat, then run sha256sum -c SHA256SUMS. All files
must pass before importing or running scripts.

## 2. Import and set the PIN (no activation or power command)

```sh
sudo -H "$(command -v nix)" --extra-experimental-features nix-command copy \
  --offline --from "file://$PWD/cache" --option require-sigs true \
  --option extra-trusted-public-keys "$(cat cache-public-key.txt)" "$(cat PC_SYSTEM)"
pc=$(cat PC_SYSTEM)
sudo "$pc/sw/bin/python3" set-network-pin.py
bash precheck.sh
```

Type your chosen six-digit PIN at both hidden prompts. Do not send it in chat.
The helper writes only the separate PIN file with mode 0600; the existing long
master token/bridge communities remain unchanged. The running old service keeps
using its original credentials until activation. The precheck uses the candidate's
actual Nix-store inventory, both systemd credentials and a DynamicUser under
ProtectHome. It does not open the API port or actuate anything. Require valid true,
operatorPinConfigured true and both bridge IDs. If it fails, stop and send output.

## 3. Test-activate only after precheck passes

This can interrupt SSH, displays and services. Stop physical tests, use only the
phone charger fixture for initial relay testing, and have the local keyboard and
monitor available. Retain the exact previously running system:

```sh
accepted=$(readlink -f /run/current-system)
printf '%s\n' "$accepted" > ACCEPTED_PC_SYSTEM
recovery_root="/var/lib/ground-station/recovery/accepted-$(date +%Y%m%d-%H%M%S)"
sudo mkdir -p /var/lib/ground-station/recovery
sudo nix-store --realise "$accepted" --add-root "$recovery_root"
pc=$(cat PC_SYSTEM)
sudo "$pc/bin/switch-to-configuration" test
```

Wait for completion. If disconnected, wait about a minute and reconnect from Mac
with ssh ground-admin@192.168.1.206, then cd ~/pc-pin-compiled-ce288b5 and run:

```sh
systemctl is-active ground-network-devices nginx greetd
systemctl --failed --no-pager
curl --fail --max-time 10 http://127.0.0.1:8080/network-api/v1/devices
```

Require all three active, zero failed units, operatorPinConfigured true, and fresh
bridge/plug status. Hard-reload the Network page to use the new UI. It should show
Operator PIN and Unlock controls. Enter the PIN and click Unlock controls: it must
say controls are unlocked before the power buttons become available. Unlock and
Cancel send no actuator command. Test Off/On/readback on the charger fixture,
then leave outputs Off. Invalid authorization and uncertain outcomes remain
separate; never assume a failed response means the physical output stayed On.
Check Grafana/cameras/Commanding still load. Do not persist or reboot into the
candidate until the operator accepts this complete pass.

## Recovery

```sh
cd ~/pc-pin-compiled-ce288b5
sudo "$(cat ACCEPTED_PC_SYSTEM)/bin/switch-to-configuration" test
```

This can interrupt SSH again. The previous system ignores the separate PIN file
and retains its original master-token access. Test activation does not change the
boot generation; if neither console nor SSH works, a reboot selects the previously
configured boot generation. No secret rollback, database deletion, switch/AP power
change or firmware update is part of this process.
