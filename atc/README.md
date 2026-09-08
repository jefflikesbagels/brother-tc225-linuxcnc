# TC-225 ATC production implementation

The production `Brother_TC225.ini` and `Brother_TC225.hal` load this M6 remap,
HAL interface, and ClassicLadder program. Do not start the machine until the
operator has reviewed the provisional positive-Z travel values and the changes
described here.

The implementation contains:

- `sequence.py`: ordered M6 motion stages, including concurrent approach X/Y
  and completion of any remaining X/Y travel after switch-triggered stopping.
- `remap.py` / `toplevel.py`: the production M6 executor with feedback barriers
  and delayed tool bookkeeping.
- `tc225_atc_cycle.comp`: coolant-state capture/restore, orientation command,
  probe selection, rotation/return permission, completion and latched faults.

The three `.comp` files were preprocessed and compiled with the matching
LinuxCNC 2.9.10 build rules under `/tmp`.
The exact components and generated ladder load together in an isolated POSIX
HAL namespace. The actual ClassicLadder runtime test covers both directions,
target/decel stopping, settling, switch bounce, permission loss, and timeout.
The complete production startup HAL also parses against hardware-free mocks of the
production pins and function order. These checks do not prove physical machine
behavior.

Each LinuxCNC host must have the compiled modules in its system module
directory before startup. If they are missing, keep LinuxCNC stopped and run:

```bash
sudo install -m 0644 \
  /tmp/tc225-atc-production-modules/tc225_atc_permissive.so \
  /tmp/tc225-atc-production-modules/tc225_atc_cycle.so \
  /tmp/tc225-atc-production-modules/tc225_atc_rotation.so \
  /usr/lib/linuxcnc/modules/
```

This installs the compiled code only; it does not start LinuxCNC or operate any
machine output.

An isolated invocation of the installed standalone interpreter confirmed that
the controlling block's `motion_to_be=-1` and cleared X/Y flags consume the M6
arguments without a subsequent implicit modal move. The fixture lives in
`tests/atc_interpreter_probe/`; it must run in a private filesystem/IPC namespace
because even the standalone interpreter creates a tool-data mmap file.

The intended program form is `T6 M6 X35 Y78`. X and Y are optional absolute
destinations in the active work coordinate system at the time of the M6; if an
axis word is omitted that axis keeps its current destination. The remap returns
the caller to its prior G20/G21, G90/G91, motion mode, feed mode, and feed value
after a successful change.

`settings.ini` contains `Z_ATC_FEED` in mm/min and separate
ordinary-home, ATC-switch, bounded-search-end, and safe-maximum Z coordinates.
The currently confirmed values are `Z_HOME=0`, provisional
`Z_ATC_SWITCH=50` mm, `INCREASING_DIRECTION=CCW`, and `XY_COORDINATES=WORK`.
The initial provisional values also use `Z_SEARCH_END=50`, `Z_SAFE_MAX=50`, and
`Z_ATC_FEED=60`. They are explicit provisional review values, not commissioned
limits. With the search endpoint equal to the assumed switch coordinate, a
late or missing switch faults the probe move rather than adding guessed
overtravel. `settings.py` rejects nonfinite, reversed, or out-of-envelope
settings; it does not change live axis limits or establish physical stopping
room.

The operator has confirmed that ATC FREE unlocks the motor for maintenance
free-wheeling. It must remain OFF during automatic tool changes.
`FREE_SEQUENCE_REVIEWED=true` records that choice. The automatic HAL path has
no writer for `atc-free`, so it remains off throughout tool changes.
Offline validation: `python3 tests/check_atc_settings.py`.

## Encoder table

`pockets.csv` is the editable commissioning table. Each row names:

- `position`: physical order around the ten-position carousel (1–10).
- `pocket`: LinuxCNC physical pocket identity, distinct from the tool number.
- `raw_code`: four-character observed bit pattern, or its decimal value (0–15).

The raw integer used by HAL is input BCD1 + 2*BCD2 + 4*BCD4 + 8*BCD8. A
four-character entry is written as BCD8/BCD4/BCD2/BCD1. The name BCD does not
establish that the numbers form ordinary binary-coded decimal or that codes
increase in physical order.
The table contains the operator-provided Gray-code sequence
`0001, 0011, 0010, 0110, 0111, 0101, 0100, 1100, 1101, 1111` for pockets
1–10 in the confirmed CCW order. Four-character entries preserve the observed
electrical bit pattern; they are not Gray-decoded a second time.

`pocket_map.py` rejects duplicate positions, duplicate codes, duplicate pockets,
missing entries, and codes outside the four-bit range. It selects direction by
physical position, taking explicit increasing and tie directions from its
caller. The production settings select CCW for both. `prepare_profile.py`
validates the production INI/HAL integration and loads the raw pattern values
`1,3,2,6,7,5,4,12,13,15` into the realtime guard.

Run the offline checks with `python3 tests/check_atc_map.py` from the repository
root. They cover all source/target pairs in both physical direction conventions
and both tie directions, using deliberately scrambled codes and pocket IDs.

## Required sequence and division of work

The remap must coordinate LinuxCNC motion and interpreter tool bookkeeping.
ClassicLadder must own the indexed carousel sequence and its state/timeouts.
HAL must route actual inputs, enforce direction exclusion, gate outputs on
permissives, and remove rotation directly on target-code AND decel detection.
The GUI must remain outside the control path.

1. Validate all configuration and the selected tool's actual physical pocket
   before starting. Save the actual coolant pump state and interpreter coolant
   modes. Require homed axes, healthy safety/drive feedback and valid position.
2. Inhibit coolant; command spindle stop and orientation while moving Z to its
   ordinary home coordinate. Require the Z move complete, stopped spindle, and
   orientation feedback before entering positive Z travel.
3. Move Z toward the ATC home switch at the configurable ATC feed. Optional
   X/Y destinations may move concurrently in active work coordinates; omitted
   axes retain their positions.
   Switch-triggered Z stopping must use a realtime motion path with a bounded
   endpoint, timeout, and allowed deceleration distance. No GUI polling stop.
4. Require ATC home input, stopped Z, and all rotation permissives. Decode the
   current code, choose the shortest direction, and command only that direction.
   Keep ATC FREE off during this automatic sequence.
5. On target code AND decel, drop rotation in HAL without waiting for a ladder
   scan. Ladder must latch the stop event so a bouncing input cannot restart
   rotation. Recheck settled target code; mismatch or timeout faults the change.
6. Restore coolant only if it was on before the successful change. Lower Z to
   ordinary home while preserving the required spindle orientation hold.
7. Acknowledge tool change and commit interpreter bookkeeping only after the
   entire sequence completes. Abort must not falsely acknowledge the new tool,
   automatically retry carousel motion, or automatically lower Z from an
   unverified tool position. Recovery must be explicit.

## Current integration findings

These are from the current configuration, not assumptions about the machine:

| Function | Current path / issue |
| --- | --- |
| Z home | `home-z` -> `joint.2.home-sw-in`; ordinary HOME=0 |
| Positive Z travel | Production AXIS_Z and JOINT_2 MAX_LIMIT are provisionally 50 mm; the physical Z+ limit remains connected |
| Z holding / brake | The former Mesa Z-brake-release assignment was removed; 7I76 output 09 is now the coolant pump. The planned replacement is the Z servo drive's HOLD interface, whose terminal, polarity, timing, and fail-safe behavior are not yet commissioned |
| ATC home | 7I76 input 09 -> `atc-zero-switch`; this is Z position, not carousel home |
| ATC area | 7I76 input 10 -> `atc-area-switch` |
| Encoder | 7I76 inputs 11–14 -> BCD1/2/4/8 |
| Decel | 7I76 input 15 -> `atc-tool-decel` |
| Direction / free | 7I76 outputs 12/13/14 <- CCW/FREE/CW; production drives mutually exclusive CW/CCW and leaves FREE without a writer |
| Orient output | 7I76 output 05 <- `spindle-orient`; the cycle drives it only with stopped-spindle and aggregate permission |
| Orient feedback | 7I76 input 31 -> `spindle-accurate-stop-in-place`; not connected to spindle.0.is-oriented |
| Coolant outputs | Production captures manual or M8 pump state, inhibits the pump and both valves during the change, restores only after verified rotation, and selects output 07 flood or output 11 washdown from HMI button 6 |
| M8/M9 | Production includes `iocontrol.0.coolant-flood` in the saved coolant request |
| Tool I/O | Production acknowledges preparation immediately and change only after verified return to normal Z home |
| Ladder | Production loads generated `atc/carousel.clp` instead of the empty `custom.clp` |
| Tools | Production uses fixed-pocket mode and rejects wear rows as ATC targets |

The installed stdglue.py warns that `selected_pocket` is a tool-data index;
the remap therefore reads the selected record's physical P number before map
lookup. Wear rows are not carousel pockets and are rejected as change targets.

The standalone interpreter test confirms that the remap consumes X/Y words so
they do not cause a second modal move. The offline remap tests cover omitted
axes, zero destinations, unit conversion, active offsets, G90/G91 restoration,
and delayed tool bookkeeping. Physical active-WCS behavior remains part of
commissioning.

## Commissioning information still required

- Measure the provisional ATC home switch coordinate, currently Z=50 mm.
- Establish a safe search endpoint, positive Z limit, approach/return feed, and
  physical stopping margin. The current 50 mm and 60 mm/min values are placeholders.
- Verify the Z servo drive's HOLD wiring and parameters, including its state
  during enable, E-stop, drive faults, and loss of power, before relying on it
  to hold the vertical axis.

No limit override or guessed positive Z maximum is acceptable. Sensor stopping
requires room for physical deceleration; the switch cannot make a moving axis
stop at zero distance. The final feed and safe search endpoint must account for
that distance.

## Verification completed and still required

`rotation_guard.h` has an offline C harness in
`tests/check_atc_rotation.c`; that harness has been run successfully.
`build_ladder.py` generates `carousel.clp`; `prepare_profile.py` validates the
production INI/HAL and regenerates only encoder/ladder data. Offline tests
cover settings, maps, motion stages, remap barriers, cycle state, profile
generation, rotation guard logic, actual ClassicLadder runtime behavior, and
complete startup HAL parsing.

Physical review and controlled commissioning must still cover input polarity,
all measured codes, positive-Z clearance and limits, deceleration margin,
orientation behavior, loss of drive/MCC/E-stop, stuck switches, aborts in each
motion stage, same-tool and duplicate requests, coolant behavior, X/Y active-WCS
destinations, and tool bookkeeping.

Review the final logic with the operator before any machine testing. Do not
restart the live LinuxCNC instance or operate outputs automatically.

References: [LinuxCNC remap documentation](https://www.linuxcnc.org/docs/html/remap/remap.html),
[spindle orientation interface](https://www.linuxcnc.org/docs/html/gcode/m-code.html#mcode:m19),
and [ClassicLadder programming](https://www.linuxcnc.org/docs/stable/html/ladder/classic-ladder.html).
