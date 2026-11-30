# Optional standard-SNMP Omada monitoring

The device-status service now supports background SNMPv2c GET monitoring for
explicitly enabled inventory entries. It exposes cached standard system/interface
readings in each existing Network device card. The shipped inventory remains
disabled; this does not establish that our hardware supports SNMP or the selected
OIDs. Vendor PoE and radio metrics/control are still separate work.

First follow [the manual probe](omada-snmp-probe.md) to establish actual firmware
support and read-only community configuration. Confirm interface indexes through
the management UI. No guessed physical-port mapping is used. Keep SNMP disabled
on unsupported firmware or v3-only configurations.

## Public inventory and private credentials

Copy the existing full inventory to the intended deployment configuration and
change only the intended device's fields, preserving ID/address/model/wiring:

```json
{
  "adapterEnabled": true,
  "snmp": {
    "version": "2c",
    "interfaceIndexes": [],
    "intervalSeconds": 10
  }
}
```

This is an entry fragment, not a replacement for the entire inventory. An empty
index list reads system information only. Add up to eight explicitly confirmed
indexes for IF-MIB operational state, description and reported Mbps. Index numbers
are not physical port numbers; the card keeps interface readings separate from
recorded wiring. Poll intervals are 5–300 seconds after each completed query.

Add this credential entry to the existing owner-only runtime JSON, preserving
other device credentials and any operator token:

```json
{
  "devices": {
    "fill-poe-1": {"community": "YOUR_READ_ONLY_COMMUNITY"}
  }
}
```

The community stays outside the Nix store/browser and is sent unencrypted by
SNMPv2c on the intended trusted LAN. It is not the web-login password. No SET or
write-community configuration is used. The existing `groundStation.networkDevices`
options select the public `inventoryFile` and private runtime `credentialsFile`,
which is delivered via systemd LoadCredential. For a changed subnet, independently
review the module's `allowedNetworks`; no egress policy is broadened automatically.

Before activation, validate local files without contacting any device:

```sh
crt-network-devices --inventory "$HOME/network-inventory.json" \
  --credentials-file "$HOME/network-credentials.json" --check-config
```

Require `valid:true` and verify `omadaSnmpDeviceIds` lists only intended devices.
Missing/invalid SNMP fields or credentials prevent startup rather than silently
querying with a default community. `--check-config` constructs adapters but never
starts polling. Apply the candidate through the normal PC test activation and
acceptance procedure. Do not run a second foreground service on the same port.

## Read and failure behavior

Each enabled Omada device has its own background thread and a single bounded UDP
GET per interval, using the manual probe's strict decoder. API requests only read
cache and never wait for an SNMP transaction. A slow/unavailable device does not
start SNMP retries or queue a power action. Disabling `adapterEnabled` restores
the inventory-only state and stops polling after the service is restarted.

Fields include device description/object ID, management-subsystem uptime and
interface count, plus explicitly selected IF-MIB indexes. Optional/unsupported
values remain unknown. The UI calls these reported interface readings; they are
not PoE state, traffic throughput or bridge association/signal metrics. Device
identity is not cryptographically authenticated by SNMPv2c.

Failed reads clear current values while retaining the last-success timestamp.
No result within interval plus five seconds becomes stale and hides values.
Page/API failures also hide readings. Recorded port wiring remains visible and
explicitly non-live. System-description text is reported by the device, not a
verified firmware/model identity. The backend keeps Omada writes unavailable
regardless of power-related fields accidentally present in its inventory.

## Later acceptance

Native Linux packaging, actual device support/fields, community restrictions,
index mapping and physical resource behavior remain unverified. Compare the
Network card with management UI/manual probe, disconnect one device's management
path and confirm unknown/stale readings with other devices/telemetry/commanding
still available, then restore it and reboot. Do not use bridge/uplink power cuts
for this check. Host, API, parser/build/lint, cached Nix and mocked desktop/mobile
checks are software evidence only. Camera PoE buttons and vendor radio metrics
are not implemented by this adapter.

The separate [standalone capability/control guide](standalone-omada-controls.md)
now covers opt-in standard-PSE reads/camera SET/read-back and explicit vendor radio
profiles. Prior interface-only/no-control statements describe the base adapter;
no control/profile becomes active without that additional explicit configuration.
