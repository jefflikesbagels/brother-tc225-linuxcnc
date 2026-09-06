# Spindle Drive I/O and Encoder Wiring Plan

This document records the proposed interface between LinuxCNC, the Mesa
7I76EU/7I85 hardware, and the GH spindle drive in the Brother TC-225.

The proposed interface consists of:

- a differential pulse-speed command, with 0–10 V analog control available as
  a simpler fallback;
- separate drive-enable, forward, reverse, and orientation commands;
- drive-ready, drive-fault, speed-reached, and orientation-complete feedback;
- differential buffered encoder feedback from the drive to the 7I85.

The installed drive model is `BKSC-25P5GH5B`. The model code identifies it as:

- `BKSC`: CTB drive product designation;
- `2`: 200 V class;
- `5P5`: 5.5 kW;
- `GH`: GH series;
- `5`: smart-card motor encoder interface;
- `B`: general control-board version.

This means the GHXB general-version connector tables apply. Exact connector
orientation and the remaining nameplate data must still be checked against the
installed hardware before wiring or applying power.

## Existing Harness Discrepancy

The installed cables have been reported as:

- T2: 8 conductors;
- T3: 14 conductors, plus an earth or shield conductor.

These are cable conductor counts, which may be smaller than the number of
available connector contact positions. A 20-position T2 plug can have only
eight contacts populated, and a 26-position T3 plug can have only fourteen
contacts populated. This would be normal for a cable that only carries the
functions needed by the original control.

Before using any pin assignment in this document, distinguish between:

1. a 20-position T2 and 26-position T3 with only 8 and 14 contacts populated;
2. connector bodies that physically contain only 8 and 14 contact positions.

The first case remains consistent with the `BKSC-25P5GH5B` general-board
manual. The second case does not match the documented GHXB hardware and would
invalidate the proposed T2 and T3 pin mappings until the installed control
board and connector labeling are identified independently.

With the drive isolated from power and both ends of each cable disconnected,
record the molded connector pin number, wire marker or color, and destination
for every populated conductor. Do not infer a pin number from wire order or
from the rear view of the mating plug.

## T2 Connector

According to the GHXB manual, T2 is the 20-pin high-density connector used for
analog speed control, programmable outputs, communications, and pulse command
inputs. Viewed looking into the drive receptacle as drawn in the manual, pins
1 through 10 run from
left to right across the upper row and pins 11 through 20 run from left to right
across the lower row. A rear or solder-side view of the mating plug will be
mirrored.

The existing eight-conductor cable is labeled for the four analog terminals and
the four differential pulse-command terminals. This is consistent with a
partially populated general-version T2 connector.

### Analog Speed Option

Only three conductors are required for the planned unipolar 0–10 V
spindle-speed command.

| T2 pin | Wire | Signal | Connect to | Purpose |
| --- | --- | --- | --- | --- |
| 1 | Red | `FS` | 7I76EU TB4 pin 3, `SPINDLE+` | Drive-generated +10 V reference |
| 3 | Yellow | `FI` | 7I76EU TB4 pin 2, `SPINDLE OUT` | Variable 0–10 V speed command |
| 4 | Black | `FC` | 7I76EU TB4 pin 1, `SPINDLE-` | Analog common |

Use one shielded three-conductor analog cable, 0.2–1 mm² as specified by the GH
manual. Route it separately from the motor, braking-resistor, and contactor
wiring. Bond the shield according to the drive and enclosure grounding design;
do not use the shield as the `FC` conductor.

Before connecting the Mesa card, verify with the drive powered but disabled
that T2 pin 1 is approximately +10 V relative to T2 pin 4. Do not short `FS` to
`FC`; the `FS` output is rated for only 50 mA.

### Existing T2 Cable

| Wire | Cable label | Expected T2 pin | GH function | Initial disposition |
| --- | --- | --- | --- | --- |
| Red | `FS` | 1 | Internal +10 V speed reference, 50 mA maximum | Use only for the analog option |
| Orange | `FV` | 2 | Bipolar −10 V to +10 V speed input | Insulate and leave unconnected |
| Yellow | `FI` | 3 | Unipolar 0–10 V speed input | Use only for the analog option |
| Black | `FC` | 4 | Analog common | Use only for the analog option |
| White | `PA+` | 17 | RS-422 pulse/phase-A command input | Use for pulse `STEP+` |
| Gray | `PA-` | 18 | RS-422 pulse/phase-A command input | Use for pulse `STEP-` |
| Green | `PB+` | 19 | RS-422 direction/phase-B command input; called `DB+` in the GHXB table | Use for pulse `DIR+` |
| Blue | `PB-` | 20 | RS-422 direction/phase-B command input; called `DB-` in the GHXB table | Use for pulse `DIR-` |

Verify each expected pin number by continuity with the drive isolated and both
ends of the cable disconnected. The `PB` labels on the existing harness differ
from the `DB` names in the GHXB connector table, but both identify the second
differential pulse-command pair in the relevant control diagrams.

The pulse pairs are command inputs to the drive. They must not be connected to
the 7I85 spindle encoder input, which receives feedback from the drive's T4
encoder output.

### Pulse Speed Option

The 7I76EU already loads five hardware step generators. Channels 0 through 2
serve the X, Y, and Z axes; channel 3 is available for the spindle pulse-speed
command. Its differential outputs can drive the GH T2 RS-422 inputs directly.

| Existing T2 wire | GH signal | 7I76EU connection |
| --- | --- | --- |
| White | `PA+` | TB2 pin 21, `STEP3+` |
| Gray | `PA-` | TB2 pin 20, `STEP3-` |
| Green | `PB+` / manual `DB+` | TB2 pin 23, `DIR3+` |
| Blue | `PB-` / manual `DB-` | TB2 pin 22, `DIR3-` |

The initial drive settings for pulse-plus-direction speed control would be:

- `A2.00 = 0`: terminal control;
- `A2.15 = 1`: pulse speed control;
- `A2.17 = 1`: use the T2 pulse input;
- `A2.16 = 1`: pulse-plus-direction format on T2.

The T2 pulse-velocity scaling parameters `Hn.57` through `Hn.62` must be
verified for the installed firmware. With a target of 1024 pulses per spindle
revolution, 6000 RPM requires a pulse rate of 102.4 kHz. The LinuxCNC hardware
step generator should run in velocity mode with its scale expressed in pulses
per spindle revolution.

In pulse mode, insulate the red `FS`, orange `FV`, yellow `FI`, and black `FC`
wires individually. Do not connect them to 7I76EU TB4.

### Mode Recommendation

Pulse-speed mode is recommended for the finished retrofit because:

- the required differential cable pairs are already present;
- the unused 7I76EU step-generator channel directly matches the drive's RS-422
  pulse and direction inputs;
- the digital command avoids analog zero offset, scaling drift, and electrical
  noise in the speed reference;
- commanded speed and direction are set by an explicit pulse scale;
- loss of the pulse stream commands zero speed, while separate `ST` and `I1`
  signals still provide drive and run enables.

Analog mode remains useful as the simpler commissioning path and as a fallback
if the installed drive firmware does not handle the documented T2 pulse mode as
expected. Neither command method replaces T4 encoder feedback to LinuxCNC.
Actual spindle feedback remains necessary for speed verification, orientation,
and rigid tapping.

LinuxCNC officially supports HostMot2 step generators in velocity mode. The
usual spindle arrangement is:

- `step_type = 0` for pulse plus direction;
- `control-type = 1` for velocity mode;
- signed `spindle.0.speed-out-rps` connected to stepgen 3 `velocity-cmd`;
- `position-scale` set in pulses per spindle revolution;
- T4 encoder feedback connected independently to `spindle.0.revs`,
  `spindle.0.speed-in`, and `spindle.0.index-enable`.

Do not connect `spindle.0.on` directly to the hardware stepgen `enable` pin.
Disabling a HostMot2 step generator stops pulses immediately and bypasses its
`maxaccel` limit. Keep the step generator enabled while the machine-control
state permits it, command zero velocity for a normal spindle stop, and sequence
the drive's T3 `I1` run-enable using zero-speed feedback or the drive's reviewed
deceleration behavior.

References:

- [LinuxCNC HostMot2 step-generator documentation](https://linuxcnc.org/docs/master/html/en/man/man9/hostmot2.9.html)
- [LinuxCNC forum: servo spindle step/direction support](https://forum.linuxcnc.org/49-basic-configuration/56175-servo-as-spindle-motor-configuration)
- [LinuxCNC forum: Mesa hardware stepgen spindle example](https://forum.linuxcnc.org/27-driver-boards/54934-mesa-7i95t-spindle-step-direction-setup-using-stepgen)
- [LinuxCNC forum: step/direction spindle deceleration issue](https://forum.linuxcnc.org/39-pncconf/49366-pncconf-mesact-step-dir-spindle-issue)

## Analog Speed Command

Use the isolated spindle interface on 7I76EU TB4.

| 7I76EU TB4 terminal | Existing T2 wire | GH `BKSC-25P5GH5B` T2 | Function |
| --- | --- | --- | --- |
| Pin 3, `SPINDLE+` | Red | T2-1 `FS` | Drive-generated +10 V reference |
| Pin 2, `SPINDLE OUT` | Yellow | T2-3 `FI` | 0–10 V speed command |
| Pin 1, `SPINDLE-` | Black | T2-4 `FC` | Analog common |

The drive would normally be configured for:

- `A2.00 = 0`: terminal control;
- `A2.01 = 1`: unipolar 0–10 V input;
- `A2.15 = 0`: analog speed control;
- `A3.23`: spindle RPM corresponding to a 10 V command.

The value of `A3.23` must come from the installed motor, drive, and pulley
arrangement. The original Brother documentation suggests a 6000 RPM spindle,
but this must be verified from the installed equipment before programming the
drive.

## T3 Connector

T3 contains the 24 V command inputs, drive status outputs, accurate-stop relay,
and fault relay. The GHXB drawing and signal table show 26 contact positions
numbered 1 through 26, despite a misleading “30-pin” caption elsewhere in the
manual. The existing T3 cable contains 14 labeled conductors plus an earth or
shield conductor; the populated contact positions still need continuity checks.

Viewed looking into the drive receptacle as drawn in the manual, pins 1 through
13 run from left to right across the upper row and pins 14 through 26 run from
left to right across the lower row. A rear or solder-side view of the mating
plug will be mirrored.

The following T3 mapping is provisional until the cable is confirmed to use
the 26-position general-version connector and every populated contact is traced.

### Observed 14-Conductor T3 Harness

The existing cable has the following wire labels. `MOA` has been interpreted as
`M0A` (the digit zero), since that is a documented T3 signal. The drive has no
T3 signal named `MC`. The operator reported continuity between pink `MC` and
purple `M1B`. If measured through the de-energized drive relay, this is
consistent with pink being `M1C`, the fault-relay common; confirm it reaches T3
pin 23 before connection.

| Wire color | Cable label | Expected general-board T3 pin | Proposed use |
| --- | --- | --- | --- |
| Red | `PV` | 1 | Protected external +24 V control power |
| Black | `SC` | 2 or 26 | Control/field 0 V; identify the populated `SC` contact by continuity |
| White | `DP` | 3 | Connect to `PV` for the selected 24 V-active input mode |
| Gray | `I1` | 6 | Pulse-speed run enable from 7I76EU TB4 `ENA` |
| Green | `I2` | 7 | Insulate in pulse-speed mode; direction is supplied by the T2 pulse pair |
| Blue | `I3` | 8 | Orientation request from 7I76EU output 03 after sequencing is implemented |
| Yellow | `I4` | 9 | Reserve for rigid tapping/position mode; insulate initially |
| Orange | `I5` | 10 | External orientation/proximity input; insulate initially |
| Brown | `M0A` (`MOA` on label) | 18 | Orientation/accurate-stop relay contact; unusable until an `M0C` common conductor is added |
| Pink | `MC` | 23 (`M1C`), pending direct pin confirmation | Fault-relay common; connect to protected +24 V after confirmation |
| Teal | `M1A` | 21 | Fault relay A contact to 7I76EU input 19 |
| Purple | `M1B` | 22 | Fault relay B contact to 7I76EU input 22 for diagnosis |
| Black/white | `Q1` | 24 | Drive-ready output to 7I76EU input 18 |
| White/black | `Q2` | 25 | Speed-reached output to 7I76EU input 20 |

With the cable disconnected at both ends and the drive isolated, verify that the
pink `MC` wire reaches T3 pin 23 `M1C`. The reported de-energized continuity from
`MC` to `M1B` is the expected state of that changeover contact, but a direct
wire-to-pin check distinguishes the relay contact from a harness splice or
labeling error. There should be no voltage applied during this test.

If pink is confirmed as `M1C`, the harness does not contain T3 pin 20 `M0C`.
The brown `M0A` conductor cannot produce an orientation-complete indication by
itself. Add an `M0C` conductor and feed it from protected +24 V before connecting
`M0A` to the Mesa input.

With `M1C` fed from protected +24 V, `M1A` is the expected fault-active contact
and `M1B` is the expected de-energized contact. Use `M1A` as the primary fault
input and verify both states from the drive output monitor. `M1B` alone is not a
drive-healthy indication because it also closes when drive power is absent;
combine fault status with the `Q1` drive-ready signal in the eventual interlock.

The observed harness has no labeled conductor for T3 pin 4 `ST`, pin 5 `RET`,
or pin 20 `M0C`. Add separate conductors for these functions.
Using the dedicated pins is preferred over reassigning a multifunction input:

- pin 4 `ST` to 7I76EU output 02, TB6 pin 19, with `Hn.00 = 1` to select the
  external enable input;
- pin 5 `RET` to 7I76EU output 07, TB6 pin 24, with `Hn.13 = 1` to select the
  external reset input.

The reset output must be implemented as a bounded pulse. Neither output should
be energized until the spindle interlocks and ClassicLadder sequence have been
reviewed.

Bond the separate cable shield/earth conductor to the T3 connector shell at the
drive end as shown in the drive manual. Do not use that conductor as `SC` or as
a 24 V load-current return.

### T3 Control Power and Input Polarity

The proposed interface uses active-high 24 V inputs so it is compatible with
the source-type Mesa field outputs.

| T3 pin | Signal | Proposed connection |
| --- | --- | --- |
| 1 | `PV` | Protected +24 V control power |
| 2 | `SC` | Control-power 0 V and 7I76EU field ground |
| 3 | `DP` | Jumper to T3 pin 1 `PV` to select NPN/24 V-active inputs |
| 26 | `SC` | Control-power 0 V; use as the nearby common for status outputs |

The drive manual recommends an external isolated 24 V control supply. Before
connecting T3 pin 1, identify and set any internal/external control-power
selection on the installed board. Do not parallel an enabled internal drive
supply with the machine's external 24 V supply.

Set or verify `Hn.16 = 1`, which makes an external 24 V level active. Confirm
this with the drive's input monitor before connecting any run command.

### T3 Commands from LinuxCNC

| T3 pin | Signal | Proposed Mesa connection | Use |
| --- | --- | --- | --- |
| 4 | `ST` | 7I76EU output 02, TB6 pin 19 | Drive enable; held on only while all spindle interlocks permit |
| 5 | `RET` | 7I76EU output 07, TB6 pin 24 | Momentary drive-fault reset |
| 6 | `I1` | Pulse mode: 7I76EU TB4 pin 5, `ENA-`; analog mode: `FWD-` | Pulse-mode run enable or analog-mode forward command |
| 7 | `I2` | Pulse mode: no connection; analog mode: 7I76EU TB4 pin 7, `REV-` | Analog-mode reverse command |
| 8 | `I3` | 7I76EU output 03, TB6 pin 20 | Spindle-orientation request |
| 9 | `I4` | Reserve 7I76EU output 11, TB5 pin 20 | Optional rigid-tapping/position-mode request; leave disconnected initially |
| 10 | `I5` | No connection initially | Optional external proximity-switch orientation input |
| 11 | `I6` | No connection | Swing function |
| 12 | `I7` | No connection | Drive-local forward jog |
| 13 | `I8` | No connection | Drive-local reverse jog |
| 14 | `I9` | No connection initially | Second orientation position selection |
| 15 | `I10` | No connection | External I/O self-learning |
| 16 | `I11` | No connection | 24 V pulse or star/delta feedback function |
| 17 | `I12` | No connection | Pulse direction or manual star/delta function |

For the recommended pulse-speed mode, use TB4 in ENA/DIR mode:

- connect 7I76EU TB4 pin 6, `ENA+`, to the protected +24 V control supply;
- connect 7I76EU TB4 pin 5, `ENA-`, to T3 pin 6, `I1`;
- leave TB4 pins 7 and 8, `DIR-` and `DIR+`, unconnected because stepgen 3
  supplies direction through the T2 differential pair;
- leave T3 pin 7, `I2`, unconnected.

This requires `spinmode = 0`. The `I1` signal is a run enable in pulse-speed
mode; direction comes from the T2 pulse-direction pair.

For the alternative analog-speed mode, use TB4 in FWD/REV mode:

- connect 7I76EU TB4 pin 6, `FWD+`, to the protected +24 V control supply;
- connect 7I76EU TB4 pin 5, `FWD-`, to T3 pin 6, `I1`;
- connect 7I76EU TB4 pin 8, `REV+`, to the protected +24 V control supply;
- connect 7I76EU TB4 pin 7, `REV-`, to T3 pin 7, `I2`.

This alternative requires `spinmode` to be nonzero. The FWD and REV outputs are
isolated transistor outputs rated for 50 mA, not normal Mesa field outputs. The
LinuxCNC interlock logic must make forward and reverse mutually exclusive.

The 7I76EU field outputs proposed for `ST`, `RET`, and `I3` are currently spare.
The wiring plan calls for them to be configured as source-type outputs with off
as their safe state; that output-mode configuration is not yet present in HAL.
`ST` must drop on E-stop, machine disable, loss of drive-ready, or a drive fault.
`RET` must be a timed pulse rather than a continuously held command. `I3` should
only assert as part of the reviewed spindle-orientation sequence.

Leave `I4` disconnected until the rigid-tapping control method is selected.
The drive's analog rigid-tapping mode expects a bipolar analog command, while
the analog fallback described here uses a unipolar 0–10 V command with separate
direction inputs.

### T3 Status Signals to LinuxCNC

| T3 pin | Signal | Proposed connection | Meaning |
| --- | --- | --- | --- |
| 18 | `M0A` | 7I76EU input 21, TB5 pin 6 | Accurate-stop/orientation complete, using the verified completion contact |
| 19 | `M0B` | No connection initially | Opposite accurate-stop relay contact |
| 20 | `M0C` | Protected +24 V control power | Accurate-stop relay common |
| 21 | `M1A` | 7I76EU input 19, TB5 pin 4, subject to relay-state test | Drive-fault relay state |
| 22 | `M1B` | No connection initially, subject to relay-state test | Opposite drive-fault relay contact |
| 23 | `M1C` | Protected +24 V control power | Drive-fault relay common |
| 24 | `Q1` | 7I76EU input 18, TB5 pin 3 | Drive ready |
| 25 | `Q2` | 7I76EU input 20, TB5 pin 5 | Speed reached / spindle at speed |
| 26 | `SC` | 7I76EU field ground | Status-output common |

The manual's relay drawing indicates `M0C` and `M1C` are relay commons, with
the A and B terminals forming the two alternate contacts. Do not assume which
contact represents healthy, faulted, positioned, or unpositioned operation.
With the drive disabled, record continuity for each contact with drive power
off and on, then use the drive's output monitor or a safely induced diagnostic
state to determine the energized function. Select or invert the HAL signal only
after that test.

Target output functions are:

- `Q1`: drive ready (`A2.20 = 3` in the applicable parameter table);
- `Q2`: speed reached (`A2.21 = 4`);
- `M0`: accurate stop complete (`A2.22 = 6`).

The manual also supplies `Hn.17` through `Hn.24` as programmable output
assignments for some operating modes and firmware versions. Confirm the active
parameter set from the drive display and verify the actual outputs rather than
assuming the listed factory defaults.

All T3 status outputs fit the 7I76EU electrical inputs. `Q1` and `Q2` are
sourcing 24 V optocoupler outputs rated for 10 mA. A 7I76EU input draws about
2.4 mA at 24 V. The M0 and M1 relays are rated for DC 30 V at 1 A.

The existing ClassicLadder program has no functional spindle or tool-changer
rungs. The current HAL also does not route these commands or status signals to
physical pins. Wiring T3 does not by itself provide the required enable,
direction, reset, fault, or orientation interlocks.

## Drive Feedback Inputs

The currently unused 7I76EU inputs beginning at input 18 provide a convenient
location for the spindle-drive feedback signals.

| Proposed Mesa input | Drive signal | Purpose |
| --- | --- | --- |
| 7I76EU input 18 | Drive ready | Permit spindle operation only when the drive is ready |
| 7I76EU input 19 | Drive healthy/fault relay | Inhibit operation when the drive faults or loses power |
| 7I76EU input 20 | Speed reached | Supply real LinuxCNC `spindle-at-speed` feedback |
| 7I76EU input 21 | Orientation complete | Permit the tool-change sequence to continue |
| 7I76EU input 22 | Zero speed, optional | Confirm that the spindle has stopped |

Use the drive's `M1` fault relay for fault feedback where possible. A
fail-safe arrangement should make the healthy signal inactive on a drive
fault, loss of drive power, broken wire, or disconnected plug. The translated
manual is unclear about which `M1` terminal is common, normally open, and
normally closed, so identify the contacts from the exact drive drawing and a
de-energized continuity test.

Drive-ready and speed-reached can use `Q1` and `Q2`. These outputs are
programmable, and the manual is inconsistent about their defaults. Verify their
assignments in parameters `Hn.17` through `Hn.22` before wiring them as named
signals.

For tool changing, use either the `M0` accurate-position relay or a `Q` output
configured for fine-positioning complete as the orientation-complete signal.

## Spindle Encoder Feedback

The motor encoder connects directly to the spindle drive's T5 encoder input.
Do not parallel the motor encoder connection into the Mesa card. Use the
drive's buffered RS-422 encoder output on T4 for LinuxCNC feedback.

| GH T4 terminal | 7I85 encoder 3, TB2 | Signal |
| --- | --- | --- |
| Pin 5, `OA+` | Pin 1, `QA3` | Encoder A+ |
| Pin 15, `OA-` | Pin 2, `/QA3` | Encoder A- |
| Pin 10, `OB+` | Pin 4, `QB3` | Encoder B+ |
| Pin 14, `OB-` | Pin 5, `/QB3` | Encoder B- |
| Pin 9, `OZ+` | Pin 7, `IDX3` | Encoder index+ |
| Pin 13, `OZ-` | Pin 8, `/IDX3` | Encoder index- |

Set 7I85 jumpers `W8`, `W10`, and `W12` down for RS-422 operation. Use
shielded twisted pairs for the A, B, and index signals, and terminate the cable
shield according to the drive and Mesa grounding instructions.

The GH manual states that T4 `PV2` and `G2` normally do not need to be connected
when T4 is supplying buffered encoder feedback to the CNC. Do not power the
encoder interface from both the drive and Mesa.

The current hardware configuration already reserves
`hm2_7i76e.0.encoder.03` for the spindle encoder.

The encoder scale cannot be finalized from the family manuals. The CTB motors
were available with 1024, 2500, 6000, and 8192 pulse incremental encoders, as
well as resolver, sine/cosine, and absolute variants. The motor encoder code and
the drive's T4 output scaling must be identified before setting the LinuxCNC
encoder scale.

## Optional Spindle Load Feedback

The GH drive can expose torque or current feedback on analog outputs `DA1` or
`DA2`. This could supply the spindle-load percentage shown by the operator
interface.

The present Mesa allocation does not have a convenient unused analog input.
Adding spindle-load feedback will therefore require an additional analog input
or a separately reviewed Mesa configuration change. Do not connect `DA1` or
`DA2` to a normal 24 V digital input.

## Required LinuxCNC Integration

After the physical connections and drive configuration have been verified, the
LinuxCNC configuration will need to:

1. Configure hardware step generator 3 in velocity mode for the T2 differential
   pulse-speed command, or connect the analog fallback to the 7I76EU spindle
   output.
2. Configure TB4 for ENA/DIR operation with pulse speed, or FWD/REV operation
   with analog speed.
3. Route drive enable, orientation, and reset through reviewed HAL or
   ClassicLadder interlocks.
4. Replace the current forced `sets spindle-at-speed true` with the actual
   speed-reached input.
5. Connect `encoder.03` position, velocity, and index feedback to the appropriate
   LinuxCNC spindle signals.
6. Prevent the tool changer from continuing until orientation-complete is true.
7. Inhibit spindle commands when drive-ready is absent or drive-fault is active.

Spindle and tool-change interlocks should remain in HAL or ClassicLadder rather
than in the QtVCP interface.

## Information Still Required

Record the following before finalizing the wiring or HAL mapping:

- complete drive nameplate electrical ratings and serial number;
- confirmation that the installed T2 connector matches the GHXB 20-pin layout;
- complete CTB motor model and encoder code;
- motor-to-spindle pulley ratio;
- actual maximum permitted spindle RPM;
- selected drive input polarity;
- final pulse-speed or analog-speed command selection;
- programmed functions of `Q1`, `Q2`, and any orientation-complete output;
- whether orientation uses the motor encoder or a separate spindle encoder.

## Safe Commissioning Sequence

All initial checks should be performed without commanding the spindle or
enabling physical outputs.

1. With control power isolated, verify terminal identities, commons, shields,
   jumper positions, and relay contacts against the exact installed hardware.
2. Verify all field voltages and input polarities with the drive disabled.
3. Use read-only HAL diagnostics to confirm that ready, healthy, at-speed,
   zero-speed, and orientation-complete inputs change as expected.
4. Turn the encoder by hand, where mechanically safe, and verify A/B counts and
   one index event without enabling the drive.
5. Review the completed HAL and ClassicLadder signal paths before restarting
   LinuxCNC or testing any output.
6. Perform powered spindle and orientation testing only under direct operator
   control after the safety-related changes have been reviewed.

## Source Documents

- [GH AC servo spindle drive manual](./%E8%B6%85%E5%90%8C%E6%AD%A5GH%E8%AF%B4%E6%98%8E%E4%B9%A6%E8%8B%B1%E6%96%87%E7%89%8820200824.pdf)
- [CTB spindle motor manual](./20151203091502.pdf)
