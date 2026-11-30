# Local read-only Starlink status probe

`crt-probe-starlink` is a manual preparation tool, not an enabled collector or
Network card. Generic WAN TCP probes remain separate. No terminal reboot, stow,
update, GPS/location request, cloud login or route modification is implemented.
Preview makes no network request and does not need grpcurl installed:

```sh
crt-probe-starlink
```

Source-checkout equivalent:

```sh
python3 ground-station/network-devices/starlink_probe.py
```

The packaged command includes grpcurl. Executing the source script requires it
on PATH. Package evaluation/host tests are complete; a native Linux package build
and real terminal query have not been run for this addition.

## Later hardware check — mini PC

First record the actual terminal model/firmware in the Starlink app. The community
client documents local access normally at `192.168.100.1:9200`. Our router's WAN
connection to Starlink may need a route for the terminal management subnet;
subscription/WAN availability alone does not establish that this route works.
Check the current route without changing it:

```sh
ip route get 192.168.100.1
crt-probe-starlink --address 192.168.100.1
crt-probe-starlink --address 192.168.100.1 --execute
```

A successful `ip route get` only describes routing selection, not reachability.
The request is fixed to `SpaceX.API.Device.Device/Handle` with `getStatus` and
plaintext local gRPC, using server reflection. The CLI accepts only RFC1918 IPv4
addresses and uses port 9200. No arbitrary RPC or request-body flag is exposed.
It disables inherited HTTP/gRPC proxy settings for the subprocess. The interface
is unauthenticated local HTTP/2; use the intended trusted LAN and verify model/
firmware against the physical terminal/app. Do not expose it to the WAN.

Read output is restricted to hardware/software versions, uptime, terminal-reported
ping latency/drop fraction, current down/up throughput and obstruction fraction/
flag. Serial IDs, location and the raw response are omitted. Null values are
unknown, not zero/healthy. Protobuf JSON can omit default values: the probe does
not manufacture zero readings for fields that were not emitted. Receive time is
not a verified device sample timestamp, uptime is not WAN uptime and throughput
is not a speed test. These are community-interface readings, not an official
stable Starlink integration guarantee.

Compare available fields with the app. Save the filtered JSON and model/firmware
for later adapter work; do not send raw debug/location output. Verify that
commanding, telemetry and LAN operation stay independent of Starlink availability.

## Failure and bounds

The gRPC operation has a five-second context deadline and three-second connect
limit; the subprocess additionally has an eight-second total limit with process-
group termination. Encoded responses are capped at 256 KiB, JSON output at one
MiB and diagnostics at 64 KiB. Raw upstream errors are not printed. Deadline,
missing grpcurl, unknown response schema, nonzero RPC status and missing reflection
support cause an unsuccessful read, not fabricated metrics.

If it fails, check the terminal/model, cable/router management route and firmware
reflection support. No automatic network changes or alternate probes are attempted.
If your firmware cannot serve this query, retain generic WAN probes and defer the
terminal adapter rather than pretending generic TCP readings are dish metrics.

## Research and verification boundary

The upstream [Starlink client](https://github.com/sparky8512/starlink-grpc-tools/blob/main/starlink_grpc.py)
uses a status-only Device/Handle query and identifies these status fields. Its
[README](https://github.com/sparky8512/starlink-grpc-tools#readme) documents local
reachability requirements. [grpcurl](https://github.com/fullstorydev/grpcurl)
provides reflection and bounded-call flags used by the probe. Our schema mappings
are source-observed, not confirmed on our terminal. Host tests use synthetic
responses and subprocesses only. Model identification, real reflection/schema,
route, native packaging and fresh readings remain pending. No automatic terminal
collector, history series, MQTT publication or dashboard card is implemented yet.
