# Ground-station network and device reference

Updated November 13, 2026 from the operator's device list, wiring description and
subsequent corrections. Statuses below are operator-reported, not a network scan.
The SK-AM64B is currently off; all other addressed devices below are reported up.

## Address and login lookup

| Device | IPv4 address | Username | Role / model |
| --- | --- | --- | --- |
| Ground Station PC | `192.168.1.206` | `ground-admin` | MINISFORUM UM560 XT; NixOS; router LAN 2; Ethernet `lan0` |
| SK-AM64B | `192.168.1.106` | Not supplied | Fill-station board; currently off; fill switch 2 port 1 |
| Fill Cam 0 / `fillcam0` | `192.168.1.103` | `admin` | Camera; fill switch 1 port 1 |
| Fill Cam 1 / `fillcam1` | `192.168.1.104` | `admin` | Camera; fill switch 1 port 2 |
| Fill Cam 2 / `fillcam2` | `192.168.1.105` | `admin` | Camera; fill switch 1 port 3 |
| Router | `192.168.1.1` | `CornellRocketry` | Ground-side LAN; optional future Starlink WAN |
| Main AP / ground-side wireless bridge | `192.168.1.101` | `CornellRocketry` | Omada EAP215-Bridge KIT unit; ground switch port 1 |
| Client AP / fill-side wireless bridge | `192.168.1.109` | `CornellRocketry` | Omada EAP215-Bridge KIT unit; fill switch 1 port 4 |
| Ground-side PoE switch | `192.168.1.100` | `CornellRocketry` | Omada ES205GP; port 5 to router LAN 1 |
| Fill-side PoE switch 1 | `192.168.1.107` | `CornellRocketry` | Omada ES205GP; cameras, client AP, switch-2 uplink |
| Fill-side PoE switch 2 | `192.168.1.108` | `CornellRocketry` | Omada ES205GP; SK-AM64B and switch-1 uplink |

The SK-AM64B image now selects Ethernet DHCP rather than Wi-Fi. `.106` remains
the intended address until its actual wired lease/MAC and router reservation are
checked. See [board Ethernet setup](../../fill-station/docs/ETHERNET_SETUP.md).
| Shelly smart plug 1 | Not supplied | Not supplied | Shelly Plug US Gen4; address/load mapping to follow |
| Shelly smart plug 2 | Not supplied | Not supplied | Shelly Plug US Gen4; address/load mapping to follow |

The AP management portal used by the operator is **https://omadaap.net**.
Keep the individual AP addresses above as the unit identifiers; portal selection
and its offline behavior have not been independently checked. Camera login pages
are believed to use HTTP; that protocol and exact camera models remain unverified.
Router/switch management HTTP versus HTTPS was not supplied.

The earlier `.107` username and `.108` password spellings were typing errors.
The operator explicitly corrected the shared sandbox password and normalized
router/AP/switch usernames to `CornellRocketry`. Cameras remain `admin` and the PC
remains `ground-admin`. The exact shared password is recorded in the local file
below, without duplicating it in this repository.

### Local credential reference

On the development Mac:

```text
~/.config/cornell-rocketry/ground-station/sandbox-network-credentials.json
```

If `XDG_CONFIG_HOME` is set, use its equivalent `cornell-rocketry/ground-station/`
subdirectory. This owner-only JSON reference contains the corrected common
sandbox password and each supplied device's username/address. The PC password is
for console login; its configured SSH access remains contributor-key-only.
The SK-AM64B's login method was not supplied in this inventory. Smart-plug logins
are also unconfirmed. No live device account/password changes were performed.

This file is an operator reference, not yet a runtime configuration consumed by
NixOS camera or network-device adapters. The independently generated EMQX,
database and Grafana service secrets remain in
`/var/lib/ground-station/telemetry-secrets.json` on the mini PC; the shared device
login password does not replace them.

## Physical topology

Port labels below follow the operator's physical numbering. VLAN assignments,
DHCP/static configuration and exact firmware revisions have not been inspected.

```mermaid
flowchart LR
  WAN["Optional Starlink"] -. "WAN; may be absent" .-> R["Router · .1"]
  R -- "LAN 2 → PC lan0" --> PC["Ground Station PC · .206"]
  R -- "LAN 1 ↔ switch port 5" --> GS["Ground PoE switch · .100"]
  GS -- "port 1" --> MAIN["Main AP / bridge · .101"]
  MAIN -. "wireless bridge" .-> CLIENT["Client AP / bridge · .109"]
  CLIENT -- "switch port 4" --> FS1["Fill PoE switch 1 · .107"]
  FS1 -- "port 1" --> C0["Fill Cam 0 · .103"]
  FS1 -- "port 2" --> C1["Fill Cam 1 · .104"]
  FS1 -- "port 3" --> C2["Fill Cam 2 · .105"]
  FS1 -- "port 5 ↔ port 5" --> FS2["Fill PoE switch 2 · .108"]
  FS2 -- "port 1" --> SK["SK-AM64B · .106 · OFF"]
```

All abbreviated addresses in the diagram start with `192.168.1.`. The mini PC's
cable goes directly to the router, rather than through the ground PoE switch.
Communication with the fill side still traverses the wireless bridge even when
the PC and SK-AM64B endpoints use Ethernet.

## Port map

### Router — `192.168.1.1`

| Port / role | Connection |
| --- | --- |
| WAN connection(s) | Optional future Starlink; exact WAN socket assignment not supplied |
| First LAN port / LAN 1 | Ground PoE switch `.100`, port 5 |
| Second LAN port / LAN 2 | Ground Station PC `.206`, Ethernet `lan0` |
| Other ports | Not specified |

### Ground PoE switch — `192.168.1.100`

| Port | Connection |
| --- | --- |
| 1 | Main AP / ground-side wireless bridge `.101` |
| 2 | Not specified |
| 3 | Not specified |
| 4 | Not specified |
| 5 | Router `.1`, LAN 1 |

### Fill PoE switch 1 — `192.168.1.107`

| Port | Connection |
| --- | --- |
| 1 | Fill Cam 0 `.103` |
| 2 | Fill Cam 1 `.104` |
| 3 | Fill Cam 2 `.105` |
| 4 | Client AP / fill-side wireless bridge `.109` |
| 5 | Fill PoE switch 2 `.108`, port 5 |

### Fill PoE switch 2 — `192.168.1.108`

| Port | Connection |
| --- | --- |
| 1 | SK-AM64B `.106`, powered through an operator-confirmed compatible PoE splitter; planned maintenance power-cycle port |
| 2 | Not specified |
| 3 | Not specified |
| 4 | Not specified |
| 5 | Fill PoE switch 1 `.107`, port 5 |

“Not specified” does not mean a port was observed empty. Actual PoE delivery,
per-port power and firmware/API control capabilities have not been measured.
Do not infer that every numbered port supports PoE from its cable assignment.

## Operation with or without Starlink

The router LAN and wireless bridge connect the local devices. Starlink is an
optional WAN uplink; local station boot, operator UI, telemetry storage and camera
streaming must work with that WAN disconnected. WAN access may be used while
preparing packages or updates, but must not become a field-startup dependency.

The mini PC is configured for IPv4 DHCP and was observed at `192.168.1.206/24`.
Its Ethernet MAC is `58:47:CA:7E:6E:15`. The SK-AM64B wired interface is `eth0`,
MAC `28:b5:e8:e3:80:8f`. The operator configured its router reservation; a serial
DHCP probe obtained `192.168.1.106` from `192.168.1.1`. That probe used a no-op
lease script, so it did not apply the address or prove routed traffic. Other
DHCP reservations/local DNS have not been verified. Keep the documented
addresses stable: the services profile's Grafana root URL currently uses `.206`.
No router, DHCP, VLAN or AP settings were changed while recording this reference.

The reported SK-AM64B-to-broker path is switch 2 → switch 1 → client bridge →
main bridge → ground switch → router → mini PC. The physical `eth0` link and DHCP reservation are confirmed from operator output.
The operator subsequently confirmed the updated Liquid OSPI image acquires .106,
reaches .206, permits wired SSH, and sends live telemetry visible in FillOps.
Ethernet, SSH and advancing telemetry returned after a further board reboot.

## Cameras and the current dashboard

| Stream name | Current camera | Legacy source address | Legacy RTSP path |
| --- | --- | --- | --- |
| `fillcam0` | `.103` | `192.168.8.206` | `/Preview_01_main` |
| `fillcam1` | `.104` | `192.168.8.137` | `/Preview_01_main` |
| `fillcam2` | `.105` | `192.168.8.185` | `/Preview_01_main` |

The path and stream identifiers come from the existing
[`go2rtc.yaml`](../../ground-station/go2rtc.yaml). The operator reports the same
cameras are in use. That makes the old RTSP path a candidate for the new addresses;
it does not verify current RTSP access, port, codec or camera configuration. The
legacy URLs omitted an explicit port. Their old credentials are not the corrected
current login reference.

The manual [`grafana.json`](../../ground-station/grafana.json) embeds a go2rtc
relay at **`192.168.8.193:1984`**, with `fillcam0` through `fillcam2`. That relay
address is historical, not a newly verified current device. The current NixOS
profile does not run that relay, and its packaged camera panel intentionally says
it is unconfigured. Camera web login from the laptop does not establish stream
access from a relay on the mini PC.

The new camera integration should use the `.103`–`.105` endpoints and corrected
private logins, retain these stream identifiers, and keep device credentials out
of browser/dashboard URLs. Camera models, live RTSP support and browser playback
still need verification. The Shelly plugs can be added once their addresses and
load assignments are supplied.

## Control-path implications

| Link | Effect of losing that link |
| --- | --- |
| Ground switch port 1 / main AP | Wireless bridge and any clients using that AP can lose connectivity |
| Fill switch 1 port 4 / client AP | Ground-side access to fill-side cameras, switches and board can be lost |
| Fill switch 1 port 5 ↔ switch 2 port 5 | Disconnects the downstream switch and SK-AM64B from the upstream fill LAN |
| Router LAN 2 | Disconnects the mini PC's wired connection |

Use these labels when implementing PoE/link controls. In particular, switching
off a device carrying the management path may prevent a later remote “on” command;
that path needs a device-local timed cycle or on-site recovery. These port controls
are not currently implemented or enabled. Bridge radio metrics and Shelly controls
also remain separate integrations; IP knowledge alone does not verify their APIs.

## Ground-station software status

The operator confirmed NixOS SSD boot, console/SSH access, Ethernet `.206`, the
operator UI, active telemetry provisioners/containers and successful Grafana
storage health. After setting the services generation as the persistent boot
default and rebooting, the operator confirmed all six telemetry units active and
the FillOps dashboard loading. This confirms automatic startup across reboot;
physical board ingestion was subsequently confirmed by advancing
`ms_since_boot_fill` in FillOps, including recovery after a board reboot.

Open the current FillOps dashboard directly at
**http://192.168.1.206:8080/grafana/d/adrc2lg/fillops**. The default-home fix is
verified in local code for a future update, not yet applied to the running PC.
Camera relay/playback, physical PRU waveform timing, kiosk, network-device controls,
signed cache/build worker and Secure Boot remain unaccepted or unconfigured.

See the [services update guide](ground-station-update.md),
[telemetry runbook](telemetry-stack.md), and
[installation/recovery guide](ground-station-install.md).


## Infrastructure adapter research (not device acceptance)

The ES205GP's published specifications list local web-based management and
PoE recovery capabilities; this does not establish a stable local write API or
SNMP control on the installed revision. Implement the PoE adapter only after
recording the actual hardware/firmware and verifying its local requests.
[Official ES205GP specifications](https://www.tp-link.com/us/business-networking/omada-switch-agile/es205gp/).

The EAP215-Bridge product specifications advertise SNMP, including v1/v2c/v3 on
listed revisions. Actual enabled access, credentials, available MIBs and RF
fields still need inspection; LAN ping must not be labeled as RSSI or RF quality.
[Official EAP215-Bridge specifications](https://www.tp-link.com/uk/business-networking/omada-wifi-wireless-bridge/eap215-bridge-kit/).

No switch/AP/Shelly write adapter is activated by the display/camera update.
The main/client bridge power paths and PoE capability/load mapping require the
control-path precautions recorded above. The operator confirms a compatible PoE splitter on fill switch 2
(`192.168.1.108`), port 1, supplies board power. This is the planned maintenance
power-cycle path. Board shutdown temporarily stops telemetry and commanding;
the upstream switches and both bridges must remain powered so port power can
be restored remotely. The candidate now includes a separate confirmed board-port exception, disabled
by default until the actual PSE mapping and writable interface are commissioned.


## November 30: Shelly 2.4 GHz access point

Operator reports the travel router is now an access point at `192.168.1.102`,
connected for power and data through a PoE splitter to **fill-poe-2 (.108), port 2**.
This port is connectivity-critical and must not offer remote power-off: doing so
would disconnect all Shelly plugs. The SK-AM64B remains on this switch's port 1.
The 2.4 GHz SSID was reported as `Shelly-2g` / `Shelly-2G`; exact case remains to
be recorded. Its password is not stored in this public reference.

There are now **three** reported plugs at `192.168.1.111`, `.113`, `.114`, all
configured to reconnect to that access point. The operator successfully controlled
them with curl. Device IDs/MACs, exact firmware, connected loads and desired labels
remain pending; these observations do not establish dashboard acceptance. Existing
plug controls remain disabled until each physical load is identified. The third
plug will be enrolled with the verified mapping rather than guessing its load.


## Commissioning evidence received November 30

The PC public deployment key is now enrolled in the board-only source key file;
existing contributor keys are preserved. It takes effect only after building and
flashing the new board FIT, not on the currently running board.

| Device | MAC | Hardware | Installed firmware |
| --- | --- | --- | --- |
| .100 | 3C:6A:D2:DF:2E:53 | ES205GP 1.0 | 1.0.1 Build 20240801 Rel.41455 |
| .107 | 0C:EF:15:D1:BE:03 | ES205GP 1.0 | 1.0.3 Build 20250609 Rel.74647 |
| .108 | A8:29:48:E8:08:BC | ES205GP 1.20 | 1.0.0 Build 20250808 Rel.39253 |
| .101 | B8:FB:B3:9E:29:D9 | EAP215-Bridge 3.0 | 1.0.5 Build 20250722 Rel.65267(5553) |
| .109 | B8:FB:B3:9E:1F:7E | EAP215-Bridge 3.0 | 1.0.5 Build 20250722 Rel.65267(5553) |

Region US is operator-reported, not verified from a label. No switch SNMP menu
was found. The bridge SNMP page has Get/Set community and source fields; its agent
was disabled in the screenshot. Bridge screenshots show RSSI snapshots of -13 and
-15 dBm and unavailable TX/RX rates (`--`); neither is proof of exposed SNMP OIDs.
Both bridge LAN1 links show 1000 Mbps full duplex. No invented SNR/rate readings.

Switch PoE screenshots confirm per-port enable controls and actual watts/current/
voltage display. .100 port 1 was ON at 3.9 W; .107 ports 1–4 at 4.6/4.3/2.1/5.5 W;
.108 port 2 was ON at 2.6 W, port 1 enabled but not supplying power. These are
snapshots, not current status or SNMP mapping evidence.

| Plug | Reported device ID | Connected load |
| --- | --- | --- |
| .111 | shellyplugusg4-e8f60a7d3ab8 | heater0 |
| .113 | shellyplugusg4-e8f60a7dd01c | heater1 |
| .114 | shellyplugusg4-e8f60a7ddde4 | heater2 |

All three report model S4PL-00116US, Gen4, firmware 1.7.99-plugusg4prod1,
build 20251021-123843/gc6531a3, component 0, authentication disabled, relay OFF
and 0 W at collection. The operator confirms each powers a tank heater. Current
source enables their local status and explicit operator-authorized manual power
requests. No automatic heater control or thermostat behavior is introduced.
This supersedes the earlier pending-address/load notes, and requires a rebuilt
PC candidate; the earlier d5d21ab compiled transfer does not contain this change.

Leave cloud-controller management disabled for the offline deployment. Cloud
management depends on internet; a future local controller is a separate option.
For switches, a vendor 6.3.2 note adds standalone SNMP for UN v1.0/v1.6 but requires
at least 1.0.8 Build 20260718 first. It does not cover our v1.20 device or establish
US compatibility. Do not jump directly from these installed versions or reuse one
firmware file across revisions. Resolve exact update paths separately.

Sources: [controller comparison](https://support.omadanetworks.com/au/document/13150/),
[ES205GP v1.0 release note](https://static.tp-link.com/upload/firmware/2026/202611/20261125/ES205GP%28UN%29_1.0_6.3.2%20Build%2020261010%20Release%20Note.pdf).
