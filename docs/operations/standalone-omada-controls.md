# Standalone Omada monitoring and camera PoE

The operator confirmed that every device is managed directly by IP in standalone
mode. This implementation does not install a controller, adopt devices or use a
controller API. It extends the existing SNMP adapter/API/Network page with:

- Standard POWER-ETHERNET-MIB administrative and detection reads.
- Explicit camera and board-splitter PoE SET, confirmation, fresh preflight and read-back.
- Mapping-bound UI/API requests, protected bridge/uplink ports and unknown outcomes.
- Read-only bridge radio profiles with explicit vendor OIDs, units and enumeration.

This is a complete conditional software path, not proof that ES205GP/EAP215
firmware implements these MIBs. SNMP support by itself does not imply PoE SET or
radio-MIB support. No compatible vendor HTTP API was established in this block;
there are no guessed HTTP login/control endpoints or automatic HTTP fallbacks.
The shipped inventory remains disabled with no write communities or radio OIDs.
If the installed agent lacks these objects, controls remain unavailable. Exact
hardware revision/firmware and actual MIB responses still determine compatibility.

## 1. Establish read-only support and mapping — mini PC

Use [manual SNMP inspection](omada-snmp-probe.md) with an existing deliberately
configured read-only community. The web-login password is not an SNMP community.
The new `--poe-index` option reads standard PSE objects without any SET:

```sh
crt-probe-omada-snmp --device fill-poe-1 --poe-index 1/1
crt-probe-omada-snmp --device fill-poe-1 --poe-index 1/1 \
  --credentials-file "$HOME/omada-snmp-read.json" --execute
```

`1/1` is an exploratory group/index example, not an asserted mapping to physical
port 1. Up to four explicit PSE indexes can be inspected. The output retains
`powerWritesEnabled:false` and `physicalPortMappingVerified:false`. Verify each
PSE group/index against actual device documentation/UI and physical wiring before
marking a mapping verified. Null admin/detection values mean unavailable; they
must not be treated as off or as permission to write.

POWER-ETHERNET-MIB objects used:

| Object | Numeric OID suffix | Meaning |
| --- | --- | --- |
| pethPsePortAdminEnable | `1.3.6.1.2.1.105.1.1.1.3.GROUP.INDEX` | 1 enabled, 2 disabled |
| pethPsePortDetectionStatus | `1.3.6.1.2.1.105.1.1.1.6.GROUP.INDEX` | 1 disabled, 2 searching, 3 delivering, 4 fault, 5 test, 6 other fault |

These definitions come from [RFC 3621](https://www.rfc-editor.org/rfc/rfc3621.html),
not an ES205GP capability claim. No ifAdminStatus/link-disable OID is written.
No per-port wattage is invented; enabled is administrative permission, not power
delivery or a working camera. Detection is a reported state, not video health.

## 2. Explicit public PoE profile

Preserve the complete existing inventory. For a switch that actually supports the
objects, add a `poe` section inside its `snmp` configuration. This fragment uses
placeholders intentionally; it is invalid until real observed values are entered:

```json
{
  "adapterEnabled": true,
  "snmp": {
    "version": "2c",
    "interfaceIndexes": [],
    "intervalSeconds": 10,
    "poe": {
      "verified": true,
      "expectedObjectId": "REPLACE_WITH_OBSERVED_SYS_OBJECT_ID",
      "ports": [
        {"port": 1, "group": "VERIFIED_GROUP", "index": "VERIFIED_INDEX", "mappingVerified": true}
      ]
    }
  }
}
```

Group/index must be integers 1–65535, physical ports 1–4, with no duplicate PSE
or physical mapping. `verified` records operator commissioning, not automatic
verification. `expectedObjectId` must match the observed enterprise object ID;
this is a reported model/capability match, not a cryptographically authenticated
or uniquely identified device. Reserve addresses and verify the unit/wiring.
SNMPv2c offers neither encryption nor cryptographic peer authentication.

In the original `ports` entry for a camera, set `powerControlEnabled:true` only
after mapping/capability verification. Keep its recorded `connectedDevice`,
`poeCapable` and `connectivityCritical` facts correct. Only these combinations can
write, in both registry and adapter checks:

| Device / address | Physical port | Recorded load |
| --- | --- | --- |
| fill-poe-1 / 192.168.1.107 | 1 | fillcam0 |
| fill-poe-1 / 192.168.1.107 | 2 | fillcam1 |
| fill-poe-1 / 192.168.1.107 | 3 | fillcam2 |
| fill-poe-2 / 192.168.1.108 | 1 | fill-station through confirmed compatible PoE splitter |

Ground bridge `.100:1`, client bridge `.107:4`, uplinks and every other port
cannot be controlled through this action, even if a power flag is accidentally set.
Board port `.108:1` additionally requires `connectedDevice:"fill-station"`,
`connectivityCritical:true`, `poeSplitterCompatible:true`, `powerCyclePlanned:true`
and explicit `powerControlEnabled:true`, plus the verified PSE profile and write
credentials. The shipped flag remains false. Off and On are separate confirmed
operations; there is no timer, toggle or automatic retry. Off stops the board's
telemetry/commanding and can interrupt recording. Stop the physical test and export important recordings first; buffered rows may be lost.
The switch and both bridges stay powered, allowing On even while the board is
off; board SSH/ping is deliberately not a prerequisite for On. Read-back proves
only the switch's administrative state; confirm the board boots and reconnects. This protection depends on truthful commissioned physical-
to-PSE mappings; software cannot detect a mislabeled physical cable or incorrect
PSE index. Never copy example indexes as if they were verified.

## 3. Private credentials and operator authorization

The existing private runtime network-credentials file gains optional
`writeCommunity` for an explicitly configured PoE device:

```json
{
  "operatorToken": "REPLACE_WITH_A_LONG_RANDOM_OPERATOR_TOKEN",
  "devices": {
    "fill-poe-1": {
      "community": "READ_ONLY_COMMUNITY",
      "writeCommunity": "EXPLICIT_WRITE_COMMUNITY"
    }
  }
}
```

Keep this file owner-only outside the Nix store, and preserve unrelated device
credentials. The reader rejects links, special files, wrong ownership/mode and
oversized files. The service receives it through existing LoadCredential config.
Use source-restricted communities on the intended LAN; do not weaken v3-only
configuration just to use this v2c implementation. No default community, write
password, operator token or public profile is installed by this change.

Without a write community, readings work but actions remain disabled. Without
the server operator token and the matching page token, all writes are denied.
Validate config with `crt-network-devices --check-config` and explicit file flags
before normal test activation. It validates only; it does not query or SET devices.
See [SNMP enablement](omada-snmp-monitoring.md) for the existing inventory/runtime
file options and LAN egress restrictions.

## 4. Explicit load command behavior

The Network page shows administrative and detection readings and explicit on/off
buttons for eligible camera/board mappings. Every click requires confirmation naming
the load, address and physical port. Board confirmation explicitly names lost
telemetry/commanding and the separate On step. It rechecks freshness, mapping digest and
load before dispatch. The protected columns/wiring remain read-only.

The bearer-protected route is
`POST /network-api/v1/devices/fill-poe-1/ports/PORT/power` with exactly
`{"on": false, "binding": "CURRENT_MAPPING_SHA256"}`. Use the UI for ordinary
operations; do not construct/replay captured requests. The binding includes the
address, reported-object expectation, PSE mapping and wiring. Changed config
invalidates an old confirmation. There is no toggle, cycle, delay or reboot API.

Backend sequence: require fresh cached device state; acquire a nonblocking
per-device operation lock; GET current reported object ID/admin/detection; reject
unsupported/mismatched state before dispatch; SET the single fixed admin OID once
if needed; GET fresh read-back. If already at the requested state, no SET is sent.
Background polling skips while an operation owns the lock; it cannot race delayed
cached values back into the result. A busy operation is rejected rather than
queued. HTTP requests/page refreshes never start writes by themselves.

Each UDP operation waits at most two seconds with no retries. If SET or subsequent
read-back is uncertain, the response is unknown, cached values are invalidated,
the UI clears its token and no automatic replay occurs. Scheduled GETs can recover
status; a new operator action still needs fresh state/confirmation. A negative
read-back is not success. Confirmation refers to administrative state only;
check video recovery separately. Agent PoE configuration may persist across its
reboot; this service never restores or reapplies a requested state at startup.

## 5. Bridge radio profiles without guessed defaults

A bridge's `snmp.radio` can describe explicitly verified TP-Link enterprise OIDs:
`verified:true`, `expectedObjectId`, and a `metrics` object. Numeric keys supported
are `rssiDbm`, `snrDb`, `rxRateMbps`, `txRateMbps`; each specification requires
`oid` and a positive `scale`. `associated` instead requires `oid`, `onValue` and
`offValue` with distinct integer enumeration values. OIDs are limited to the
TP-Link enterprise subtree `1.3.6.1.4.1.11863`; there are no arbitrary browser OID
queries, SETs, device scans or default radio mappings.

The adapter GETs these with existing polling, requires the configured reported
object ID to match, checks ranges/units, and clears values on stale/failure.
The Network card shows RSSI, SNR, reported RX/TX link rates and association only
when configured and available. Missing/unsupported fields stay unknown. Peer
identity/direction and scale must come from the actual device MIB/profile;
RSSI is not ping latency and link rate is not measured throughput.

No verified EAP215-Bridge radio OIDs were found for our exact firmware in this
block. The configurable read/API/UI path is implemented and mock-tested; an
actual EAP215-specific mapping remains unfinished. Do not fill placeholder OIDs
from another AP model. If the needed fields exist only in the standalone web UI,
a model-specific web adapter will still be needed after its interface is known.

## 6. Verification and remaining device acceptance

Software checks cover the fixed SET wire format, camera/protected-port rules,
read-back, stale invalidation, missing/changed identity, busy/no-queue behavior,
API authorization/binding, unknown outcomes, UI cancel/confirmation and mapping
changes, radio profiles and original Shelly behavior. No live switch write,
firmware change, bridge power cut, native package build or controller action was
performed. Mocked success is not ES205GP/EAP215 compatibility evidence.

On return, first record actual revision/build and complete read-only GET/mapping
checks. Enable only one verified camera mapping; explicitly confirm off/on and
video recovery. Check wrong/unsupported profiles stay disabled, unknown results
are not retried, other LAN services remain available, and reboot sends zero SETs.
Then enroll additional camera ports. Keep recovery access and do not use bridge
power cuts to simulate faults. If the installed agent lacks the standard PSE
objects or writable capability, keep controls off and pursue its actual standalone
web interface; this code deliberately does not guess that interface.

## EAP215 radio evidence to collect

TP-Link's [standalone antenna-alignment guide](https://support.omadanetworks.com/my/document/48781/?app=web)
shows a direct-IP web path: **Bridge Network → Bridge APs List → Align**.
It displays current RSSI for both bridge ends and separate antenna-chain values.
This establishes a manual readout, not a published polling API or a verified
SNMP mapping. Do not label either antenna chain as the opposite bridge end.
The [product support page](https://support.omadanetworks.com/us/product/eap215-bridge-kit/v2/?resourceType=download)
is revision-specific; select the installed revision before using its downloads.

At the next hardware session, record this small evidence set for both
`ground-bridge` (.101) and `fill-bridge` (.109):

1. Exact model, hardware revision, region and full firmware version from the
   label/status page. Record each end independently.
2. Whether SNMP is available/enabled, supported versions and any downloadable
   MIB offered for that exact revision. Keep communities/passwords private.
3. Run the existing read-only SNMP probe for each end if compatible SNMPv2c
   access is already configured; retain its sanitized object ID/description.
4. Record the labels and units shown in the bridge list/alignment page, including
   whether RSSI is one current value per end or separate antenna-chain values.
   Do not change alignment, channels, pairing, radio settings or power.

Those facts determine whether to fill the existing explicit OID profile or
implement a firmware-specific read-only web adapter. Public material reviewed
here did not establish the required radio OIDs or a supported HTTP endpoint.
No model-specific radio adapter is claimed complete. Unsupported readings stay
unavailable; generic reachability/RTT must not be substituted for RF quality.
Both bridge power paths remain excluded from every remote power command.
