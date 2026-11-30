# EcoFlow read-only enrollment check

The optional RIVER 2 Pro integration starts with a manual developer-cloud probe.
It is packaged as `crt-probe-ecoflow`. An optional isolated background collector
and Network page card are also implemented, disabled by default. Local commanding does not depend on them. Optional AC-bank controls are under development and remain disabled until account and device support are verified.

Both Wi-Fi bridges must remain powered: never expose their PoE ports or any shared supply feeding them as remote power controls. This also applies to Shelly plugs and the EcoFlow AC bank. A remotely switched bank must contain only its declared electronics loads, with no bridge or other network infrastructure attached. Software protection relies on accurate physical wiring and load mappings.

The four AC load labels are FillStation0–3; supported control is one shared bank, not individual sockets. USB-C is labeled SK-AM64B and powers the board itself. A maintenance power cycle of that board is acceptable, including temporary loss of telemetry and commanding, but independent USB-C switching is not verified or implemented. Do not use whole-station shutdown or the 12V/car command as a substitute.

Before testing, enroll the station in an EcoFlow developer account and obtain its
access key, secret key and serial. Confirm the account API region (US or EU).
Both the station and mini PC need internet for this check. Offline operation of
the rest of the ground station remains independent. Do not put developer secrets
in the repository, Nix configuration, command arguments or browser.

On the mini PC, create an owner-only file using an editor:

```sh
install -m 600 /dev/null "$HOME/ecoflow-credentials.json"
${EDITOR:-nano} "$HOME/ecoflow-credentials.json"
```

Contents, with your actual developer keys:

```json
{"accessKey":"DEVELOPER_ACCESS_KEY","secretKey":"DEVELOPER_SECRET_KEY"}
```

Preview first, then explicitly execute (substitute your serial and region):

```sh
crt-probe-ecoflow --region us --serial YOUR_SERIAL
crt-probe-ecoflow --region us --serial YOUR_SERIAL \
  --credentials-file "$HOME/ecoflow-credentials.json" --execute
```

Source-checkout equivalent: `python3 ground-station/network-devices/ecoflow_probe.py`
followed by the same arguments. The preview performs no network or credential
reads. Execution sends only an enrolled-device-list GET and, if the selected
serial is online, a quota GET. HTTPS verification is enabled, redirects and
ambient proxies are disabled, each request has a five-second socket timeout and
a one-MiB response cap. This timeout is not a hard total wall-clock deadline.
The probe prints selected metrics, not raw responses or credentials. Failure
messages deliberately omit upstream content.

Compare battery percentage and aggregate input/output watts with the EcoFlow
app under a noncritical load. `null` means absent/invalid, not zero.
`cloud-reports-offline` skips quota retrieval. `cloud-snapshot` means a cloud
response arrived: its receive time does not establish device sample freshness.
No per-socket metrics, socket control, local offline API or enrollment success
has been verified on our hardware. Model identity must be confirmed manually;
matching an enrolled serial alone does not identify its product.

If it fails, check file ownership/mode, enrollment, account region, WAN and system
clock. Do not paste keys into error reports. If this model/account cannot enroll,
leave this integration disabled. Bank controls still require separately validated
load mapping and read-back.

## Optional background monitoring after enrollment

After the manual read succeeds, install the private JSON at a persistent runtime
path, owned by root with mode 0600. Set these NixOS options in the deployment
configuration (never embed key values):

```nix
groundStation.ecoflow = {
  enable = true;
  region = "us"; # Explicitly select the account's US or EU API region.
  serial = "YOUR_SERIAL";
  credentialsFile = "/var/lib/ground-station/ecoflow.json";
  intervalSeconds = 30;
};
```

Deploy with the normal ground-station procedure. The separate `ground-ecoflow`
service receives keys through systemd LoadCredential; the Nix store and browser
never receive them. It needs DNS and outbound HTTPS; its service does not restrict
egress by vendor IP because those addresses vary. The existing LAN device
service's IP policy is unchanged. No `network-online.target` boot wait is added.
The collector has a 20-second subprocess deadline and resource limits. Reads at
`/ecoflow-api/v1/ecoflow` return only cached selected metrics, with no serial or
credentials. It is a public read-only endpoint on the existing dashboard LAN.

The card distinguishes pending, cloud-reported offline, unavailable and stale
reads. Failed reads clear metrics immediately. Cached results older than the
configured interval plus 25 seconds become stale; browser/API failures also hide
metrics. Even successful reads explicitly say device sample time is unknown.
When disabled, nginx returns a disabled JSON status without starting a collector
or making any EcoFlow requests.

Later hardware checks: compare the card with the app, disconnect WAN and confirm
metrics become unavailable, restore WAN and confirm recovery, then reboot and
verify the credential file and service persist. Confirm local telemetry,
commanding and Shelly eligibility remain independent throughout. Do not actuate
any EcoFlow output during this read-only check.

Protocol and field references (community implementation, not a vendor support guarantee):
[public API client](https://github.com/tolwi/hassio-ecoflow-cloud/blob/main/custom_components/ecoflow_cloud/api/public_api.py),
[RIVER 2 Pro fields](https://github.com/tolwi/hassio-ecoflow-cloud/blob/main/custom_components/ecoflow_cloud/devices/internal/river2_pro.py).
The [official developer portal](https://developer.ecoflow.com/us/document/introduction)
requires JavaScript; its model/account support must be checked during enrollment.

## Optional output-bank readings and time estimate

The existing quota GET now also filters these optional fields from the community
RIVER 2 Pro mapping; it sends no additional cloud request or write:

| Card/API field | Quota key | Interpretation |
| --- | --- | --- |
| AC output watts | `inv.outputWatts` | Reported AC-bank output, not individual sockets |
| 12V DC output watts | `pd.carWatts` | Reported car/12V output; excludes USB |
| AC reported enabled | `mppt.cfgAcEnabled` | Explicit boolean or integer 0/1 only |
| 12V DC reported enabled | `pd.carState` | Explicit boolean or integer 0/1 only |
| Device time estimate, minutes | `pd.remainTime` | Device estimate; not guaranteed discharge runtime |

Missing, malformed and unsupported values stay unknown. Numeric time values
outside 0–5000 minutes are rejected as unknown instead of transformed to zero;
that conservative bound follows the community duration implementation, not an
official hardware guarantee. Reported zero is preserved and must not be read as
proof of an empty battery. Enabled/off state is not inferred from watts and does
not prove power delivery. Estimate charge/discharge semantics and zero/sentinel
behavior still need comparison with the actual device/app.

The collector and Network card clear all bank readings/flags and time estimates
on offline, failed or stale reads. An older collector that omits these fields
continues to show the existing aggregate readings while the optional fields show
unknown. Disabled mode returns nulls and starts no service or cloud traffic.
No controls are implemented. Actual account/model support remains unverified;
compare each available field with the app after enrollment before relying on it.

Additional source references: [RIVER 2 Pro bank keys](https://github.com/tolwi/hassio-ecoflow-cloud/blob/main/custom_components/ecoflow_cloud/devices/internal/river2_pro.py),
[duration sensor units/filter](https://github.com/tolwi/hassio-ecoflow-cloud/blob/main/custom_components/ecoflow_cloud/sensor.py).

## Conditional AC-bank controls

The source now includes a fixed AC-bank command path and a separate confirmation
on the Network page. Both monitoring and control remain disabled by default.
No startup action changes output power. No independent socket, USB-C, 12V or
whole-station command is exposed.

Before enabling controls, verify the developer account supports this exact
RIVER 2 Pro, the AC read-back field, and the REST command profile. The current
candidate uses PUT `/iot-open/sign/device/quota`, module 5, `acOutCfg`, and
`enabled` with unchanged-setting values for voltage/frequency/X-Boost. Its
model-specific mapping comes from the community integration; compatibility with
this account's REST API has not been verified. Do not set `capabilityVerified`
merely because the host tests pass. If unsupported, retain monitoring only.

After that verification, the optional configuration is:

```nix
groundStation.ecoflow.acControl = {
  enable = true;
  capabilityVerified = true;
  connectedLoad = "FillStation0–3";
  excludesNetworkInfrastructure = true;
};
```

This also requires the existing monitoring configuration. Add `operatorToken`
(a separate printable ASCII token of 24–512 characters) to the same owner-only
runtime credentials JSON used for `accessKey` and `secretKey`. Keep it outside
the Nix store and repository. Enter that token in the EcoFlow-specific field;
it remains only in the open page's memory.

The service checks device enrollment, online state and model before dispatch.
It sends at most one PUT, then checks the cloud-reported bank state. A lost or
invalid response leaves the outcome unknown and clears the browser token; it
never automatically retries. Read-back confirms only the cloud-reported bank
state, not actual voltage delivery or individual socket consumption.

Host validation covers command construction/signing, preflight rejection,
binding/token checks, unsupported routes, concurrency and unknown outcomes.
Mocked browser validation covers labels, cancellation, the fixed AC route,
unknown-outcome locking and mobile layout. Actual developer enrollment, REST
compatibility, power switching and watt readings remain untested on hardware.
USB-C monitoring uses the optional `pd.typec1Watts` field; absent data is shown
as unavailable. USB-C maintenance power cycling remains a future capability
pending an independently supported command and remote recovery check.
