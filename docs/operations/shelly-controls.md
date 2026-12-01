# Manual Shelly controls on Network devices

Current source follows the operator's December 1 instruction: **no token, PIN or
unlock is required for network-device power commands on the station LAN**. This
supersedes the older token/PIN flow and operator-pin-handoff instructions. Existing
private token/PIN files are retained for older recovery generations, but the current
network service does not use them for authorization or load the PIN credential.
Cloud EcoFlow enrollment/control remains a separate deferred integration.

The three configured plugs are .111 heater0, .113 heater1 and .114 heater2. Each
is an operator-identified tank-heater supply. The API still requires enabled
configuration, powerControlEnabled true, a verified connectedLoad, valid component
and an allowed physical target. Device credentials remain private runtime data.
Both Wi-Fi bridges and the Shelly access point supply remain excluded from power
controls. Read status alone never authorizes an unmapped infrastructure output.

## Operator flow

1. Open /network and wait for fresh device status. There is no login/unlock step.
2. Select Turn on/off for the intended plug. The button matching its reported
   current state is disabled. Review the exact load/IP in the confirmation.
3. Confirm once, or Cancel to send nothing. Await the relay readback and physical
   load response. Relay state does not prove the connected equipment is healthy.
4. After each request, the UI immediately refreshes status and re-enables eligible
   controls when fresh readings arrive. It does not replay a power request. A
   Refresh status button is available if reads fail or appear stuck.
5. For an unknown outcome, inspect the physical output and fresh reported state
   before making another explicit request. Do not assume a failed response means
   that power did not change. Known false/zero remains distinct from unknown.

Requests use same-origin JSON POSTs without an Authorization header. The backend
remains bound to loopback behind the LAN reverse proxy; no CORS support is added.
JSON-only request bodies, strict device selection, mapping checks and bounded
requests/readback remain. This is deliberately trusted-LAN manual control, not
internet-exposed access. No automatic heating/thermostat logic is introduced.

Controls remain disabled for stale/unavailable/unknown state, missing mappings,
protected equipment and in-flight writes. A busy device rejects writes rather
than queuing them. Pre-command polling responses cannot replace post-command
state. The scheduler cancels obsolete polls and makes one immediate fresh read
when a write completes, instead of waiting for the next periodic poll.

## Evidence and remaining acceptance

Before this update, the operator confirmed an actual .114 Off command through
the station API: HTTP 200, confirmed true and output false; direct Shelly status
and physical charger behavior agreed. Metering changed with a phone/charger load.
The original browser failure cause was not established by this terminal success.
The PIN candidate subsequently allowed real UI control, but the operator reported
controls staying disabled after a command and then explicitly removed PIN/token
requirements. The revised browser regression tests repeated On/Off without any
unlock, immediate status recovery, cancellation, unknown/no replay, stale recovery,
polling races, changed-load cancellation and protected PoE targets.

New source/host tests are not hardware acceptance. Retest with the charger fixture,
then the remaining plugs, before persistent boot selection. Switch PoE protocol
commissioning, bridge RSSI OIDs and deferred cloud devices remain separate work.
