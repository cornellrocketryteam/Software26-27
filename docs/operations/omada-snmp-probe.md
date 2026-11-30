# Read-only Omada SNMP capability probe

`crt-probe-omada-snmp` prepares a standards-based read path for the recorded
switches/bridges. It is a manual capability probe, not automatic collection or
PoE control. No SET, walk, firmware update, configuration change or scan exists.
Nothing contacts a device on startup or preview.

## Why this path is conditional

TP-Link's ES205GP firmware 6.3.0 release note lists SNMP support for hardware
v1.20/v1.26. That does not establish support for our revision, installed firmware
or region. EAP215 Bridge V2 specifications list SNMP support, but our actual
revision/configuration remains unknown. These are possible supported read paths,
not evidence that our devices already expose them.

Record hardware revision, region and firmware from the label/management page
first. Do not upgrade or downgrade firmware based solely on these notes; any
firmware change needs the exact compatible model/revision and its own maintenance
plan. The release note also documents downgrade/cloud-authentication caveats.
If the installed UI has no supported SNMP mode, keep the existing HTTP inspection
and inventory-only behavior pending interface research.

Sources: [ES205GP release note](https://static.tp-link.com/upload/firmware/2026/202611/20261125/ES205GP%28UN%29_1.20_6.3.0%20Build%2020261010%20Release%20Note.pdf),
[EAP215 V2 specifications](https://www.tp-link.com/us/business-networking/omada-wifi-wireless-bridge/eap215-bridge-kit/v2/).

## Preview — no credentials or network

On the mini PC after installing the candidate network tools:

```sh
crt-probe-omada-snmp --device fill-poe-1
```

Source-checkout equivalent: `python3 ground-station/network-devices/omada_snmp.py`
with the same arguments. Select only an existing inventory ID: `ground-poe`,
`fill-poe-1`, `fill-poe-2`, `ground-bridge` or `fill-bridge` (check the actual
inventory IDs if changed). No arbitrary address or subnet option is provided.
Preview lists the selected address, UDP port 161 and exact standard OIDs.

## Explicit read — only if a read-only community is configured

This probe supports SNMPv2c only, not v3. Use an existing deliberately configured
read-only community and source-address restrictions where supported. Do not
assume the web-login password is an SNMP community or enable write access.
SNMPv2c sends community strings/readings unencrypted and does not authenticate
the device cryptographically; this mode is for the intended trusted LAN only.
Do not weaken an existing v3-only configuration for this probe; leave it deferred
and use a compatible future adapter instead.

Create a persistent owner-only JSON credential file with an editor, without
putting the value into command arguments, repository or Nix configuration:

```sh
install -m 600 /dev/null "$HOME/omada-snmp.json"
${EDITOR:-nano} "$HOME/omada-snmp.json"
```

Contents:

```json
{"community":"YOUR_READ_ONLY_COMMUNITY"}
```

Then explicitly query one device:

```sh
crt-probe-omada-snmp --device fill-poe-1 \
  --credentials-file "$HOME/omada-snmp.json" --execute
```

Each device may require its own file/community. The command opens one connected
UDP socket, sends one GET packet, waits up to two seconds and performs no retry.
It reads only bounded system-description, object-ID, management-uptime and
interface-count scalars. Uptime is the management subsystem's TimeTicks converted
to seconds, subject to counter wrap; it is not guaranteed device/WAN uptime.
Descriptions are device-reported text, not independently verified identity.

## Explicit interface indexes

After determining an index from the device's supported management interface,
preview/read up to eight unique indexes:

```sh
crt-probe-omada-snmp --device fill-poe-1 --interface-index 1
crt-probe-omada-snmp --device fill-poe-1 --interface-index 1 \
  --credentials-file "$HOME/omada-snmp.json" --execute
```

Index 1 here is an example, not a claim that it maps to physical port 1. Each
requested index reads IF-MIB description, operational-status enumeration and
ifHighSpeed (Mbps). Operational values 1–7 mean up, down, testing, unknown,
dormant, not-present and lower-layer-down respectively. Link status/speed is not
PoE state, measured traffic throughput or bridge association/radio signal.
`physicalPortMappingVerified` and `powerWritesEnabled` always remain false.
Unsupported exception values or invalid/missing metrics become null, never zero
or healthy. Vendor-specific PoE/radio MIBs still need model/firmware evidence.

## Bounds and handoff

Request packets are limited to 1400 bytes and responses to 16 KiB, with bounded
BER lengths, field counts, OID decoding and text. Version, response type, request
ID, community and exact requested OID list are checked. This is a small strict
SNMPv2c GET decoder, not a general SNMP library. Preview reads no secrets; output
omits the community and packet/error dumps. Invalid files/protocol, timeout,
rejected requests and absent support exit unsuccessfully with a generic message.
An unavailable read does not change any adapter configuration.

Record model/revision/firmware, the filtered report and confirmed ifIndex-to-port
mapping when available. No public report should include the community file.
The next adapter stage can then use verified standard fields and compatible
vendor MIBs. Keep camera power writes disabled, especially connectivity-critical
bridge/uplink ports. No live SNMP, native package build, installed firmware support,
physical mapping, PoE state or radio metrics were validated here. Host protocol/
transport/file tests and cached Linux packaging evaluation passed only.

Protocol references: [SNMP operations](https://www.rfc-editor.org/rfc/rfc3416.html),
[IF-MIB](https://www.rfc-editor.org/rfc/rfc2863.html).

Read-only `--poe-index GROUP/INDEX` inspection is now available. It GETs standard
PSE administrative/detection objects without SET and without claiming a physical
port mapping. See [standalone commissioning](standalone-omada-controls.md).
The manual probe still offers no write operation; conditional controls live in
the authenticated, separately configured API/UI path.
