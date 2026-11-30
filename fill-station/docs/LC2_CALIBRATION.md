# Second load-cell calibration

Hybrid-test LC2 is ADC2 CH2. The operator confirmed that the older larger-range
load cell uses the recovered amplifier scaling:

```
LC2 scaled = signed raw ADC count * 1.69661 + 75.37882
```

Units and rated range have not been supplied. Display **scaled (units unconfirmed)**,
not PSI, pounds, kilograms or newtons. There is no automatic zero/tare, absolute
value, clipping or extrapolated alarm threshold. A valid zero count maps to
75.37882; it does not imply zero load. Compare unloaded and known reference loads
before interpreting physical force.

## Exact historical provenance

Read-only inspection of `/Users/ronit/Software25-26`, including the locally
available `origin/leaktest_ready` history, found:

- `e6689bc4` (January 18, 2026, “Make or Break moment”):
  `fill-station/src/main.rs` introduced `LOADCELL_SCALE = 1.69661` and
  `LOADCELL_OFFSET = 75.37882`, applied to ADC2 CH1's raw counts.
- `ee5f6adf` (January 22) and `9236ece3` (February 28) retained that formula.
- `eeb2e91b` (February 5, quadratic scaling) changed pressure scaling, **not** this
  linear load-cell formula. The later February 6 revert did not remove the load
  formula.
- `e65daf61` (March 18) replaced it with `0.264 * raw - 14.9`, today's LC1 scaling.

Both the old and current ADS1015 drivers use signed conversion values shifted
right by four bits; apply the formula to those counts, not volts or unshifted
16-bit register words. Both configurations use gain One (±4.096 V).
Historical placement was CH1; the current operator-approved LC2 placement is CH2.
The operator confirmed amplifier/scaling applicability; Git alone did not establish
sensor identity or engineering units.

## Current paths

Only Hybrid-test applies this calibration to ADC2 CH2's WebSocket scaled reading.
LC1, normal Hybrid ownership and Liquid behavior are retained. MQTT and database
retain raw/voltage/validity under the existing protobuf tags, avoiding a wire or
receipt-identity migration. The Hybrid-test Grafana view derives LC2 Scaled from
valid stored raw counts; its panel documents the formula. Commanding derives the
same formula from valid raw counts rather than trusting an unrelated channel scale.

CSV schema 4 adds `LC2_Scaled`, retaining raw/voltage/validity and all existing
columns. Read by column name; no consumer should assume fixed positions. Empty
or invalid readings stay unavailable. Older recordings remain interpretable from
their headers and schema; they are not rewritten. Stored raw telemetry supports
later recalibration without modifying the recorded measurement.
