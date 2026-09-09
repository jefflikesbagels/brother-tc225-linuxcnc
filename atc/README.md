# TC-225 ATC architecture and selectable implementations

The production `Brother_TC225.ini` and `Brother_TC225.hal` load this M6 remap
and one selected HAL/ClassicLadder backend. Do not start the machine until the
operator has reviewed the provisional positive-Z travel values and the changes
described here.

The implementation contains:

- `sequence.py`: ordered M6 motion stages, including concurrent approach X/Y
  and completion of any remaining X/Y travel after switch-triggered stopping.
- `remap.py` / `toplevel.py`: the production M6 executor with feedback barriers
  and delayed tool bookkeeping.
- `tc225_atc_cycle.comp`: coolant-state capture/restore, orientation command,
  probe selection, rotation/return permission, completion and latched faults.

The three `.comp` files are preprocessed and compiled with the matching
LinuxCNC 2.9.10 build rules into the project-local ignored `atc/build/`
directory.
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
  atc/build/tc225_atc_permissive.so \
  atc/build/tc225_atc_cycle.so \
  atc/build/tc225_atc_rotation.so \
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
   before starting. Capture whether manual or program flood coolant requests the pump. Require homed axes, healthy safety/drive feedback and valid position.
2. Inhibit coolant; command spindle stop and orientation while moving Z to its
   ordinary home coordinate. Require the Z move complete, stopped spindle, and
   orientation feedback before entering positive Z travel.
3. Move Z toward the ATC home switch at the configurable ATC feed. Optional
   X/Y destinations may move concurrently in active work coordinates; omitted
   axes retain their positions.
   Switch-triggered Z stopping uses the motion probe path with a bounded
   endpoint. Physical deceleration distance must still be established. No GUI polling stop.
4. Require ATC home input, stopped Z, and all rotation permissives. Decode the
   current code, choose the shortest direction, and command only that direction.
   Keep ATC FREE off during this automatic sequence.
5. On target code AND decel, drop rotation in HAL without waiting for a ladder
   scan. The realtime guard latches the stop event so a bouncing input cannot restart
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

## Architecture guide

### Start with the four responsibilities

This ATC is a cooperating system rather than one program. Follow a request
through these four parts:

| Part | Responsibility | Runs where |
| --- | --- | --- |
| Python M6 remap | Orders the motion stages, waits for feedback, updates tool bookkeeping | LinuxCNC interpreter/task |
| HAL wiring | Connects named signals between motion, components, ladder, and Mesa | Configuration of the realtime signal network |
| Three custom HAL components | Aggregate permission, track whole-cycle state, decode position and gate carousel outputs | Servo thread |
| ClassicLadder | Authorize rotation, time the rotation and settling, latch completion/fault | Realtime ladder refresh |

The GUI reads these signals for the ATC page and Diagnostics. It does not run
the automatic sequence. Closing or delaying a GUI paint operation is not how
a carousel stop is detected.

```mermaid
flowchart TD
    Program[Program: T6 M6 X35 Y78] --> Remap[Python remap and motion stages]
    Remap --> Motion[LinuxCNC motion planner]
    Motion --> Axes[Existing axis HAL and step generators]
    Motion -->|Request bits and target position| Cycle[Cycle component]
    Inputs[Mesa input signals] --> Permission[Permission component]
    Permission --> Cycle
    Inputs --> Cycle
    Cycle -->|Rotation permission| Guard[Rotation component]
    Motion -->|Rotation request| Ladder[ClassicLadder carousel sequence]
    Motion -->|Rotation request| Guard
    Inputs -->|Encoder bits and decel| Guard
    Ladder -->|Rotate authorization| Guard
    Guard -->|Stopped, match, fault| Ladder
    Guard -->|CW or CCW| Outputs[Mesa carousel outputs]
    Ladder -->|Verified and fault| Cycle
    Ladder -->|Verified through motion input| Remap
    Cycle -->|Orientation and completion feedback| Remap
    Cycle --> Aux[Orientation, coolant and probe routing]
```

### What a module, component, pin, signal, and function mean

A `.comp` file is source code for a LinuxCNC HAL component. LinuxCNC's build
tools translate it into C and compile a `.so` shared library. That installed
library is what `loadrt` loads. On this LinuxCNC userspace realtime setup,
it is not a custom Linux kernel driver and does not replace the Mesa driver.

For example, startup.hal contains:

```hal
loadrt tc225_atc_cycle names=tc225-atc-cycle
addf tc225-atc-cycle servo-thread
```

`loadrt` creates the component instance and its pins. `addf` schedules its
function to execute repeatedly. Loading a component alone does not schedule
its calculations.

A **pin** is a component's input or output. A **signal** is the named connection
joining pins. A **parameter** configures a component, such as the encoder table.
A **function** is the calculation scheduled in a realtime thread.

For example:

```hal
net atc-rotation-permitted <= tc225-atc-cycle.rotation-permitted
net atc-rotation-permitted => tc225-atc-rotation.permitted classicladder.0.in-01
```

The cycle component writes one boolean signal. Both the rotation component and
ClassicLadder read it. The arrows help people read the connection; the pins'
declared directions determine who can write. HAL is the wiring here, not an
imperative instruction to run those readers immediately.

A software output pin also does not inherently mean a physical output. Only
when HAL connects it to a Mesa output pin does its value become a hardware
command at the Mesa write step.

### Why the custom components were created

The three-component split is an implementation choice, not a LinuxCNC
requirement. The intent was to give three different responsibilities separate,
inspectable interfaces and to keep repeated output decisions in the realtime
thread.

| Component | Reason for creating it | Alternative and tradeoff |
| --- | --- | --- |
| `tc225_atc_permissive` | Gives the ATC one aggregate permission from ten conditions plus the watchdog | Stock AND/NOT components or ladder contacts could do this. This is the least essential custom module; its benefit is a compact interface, at the cost of another installed binary |
| `tc225_atc_cycle` | Centralizes saved coolant state, probe selection, orientation gating, completion, and latched cycle faults | More of this could live in ClassicLadder. The current choice makes the state logic directly testable in a C harness, but requires reading C and installing a module rather than editing rungs |
| `tc225_atc_rotation` | Combines the measured code table, shortest-direction selection, target latching, direction exclusion, and target/decel stop | A larger ladder or stock-component network is possible. Compact C makes the lookup and state transitions easier to exercise across all pocket pairs; the stop calculation directly gates outputs before Mesa write |

The components could also be combined into one module. Separate modules make
responsibilities and tests smaller, but add installation and interface upkeep.
There is no claim that three modules are inherently safer or faster than one.

There is now a second implementation for comparison. The
[backend guide](backends/README.md) explains how the stock HAL/ClassicLadder
path performs the same jobs and how one INI setting selects exactly one
implementation at startup. The module backend remains the default.

The actual division is important: **ClassicLadder owns the carousel's timed
rotation/verification sequence, not the entire M6 sequence.** Python owns motion
stage order, and the cycle component owns substantial whole-cycle state. This
is a hybrid design. Moving more state into ladder would be an architectural
change, not merely a different way of displaying the existing program.

The realtime guard does not make this a certified safety system. Its advantage
is a defined software evaluation path; electrical interlocks, actual feedback,
communications, drive behavior, and mechanical stopping still matter.

### How startup assembles the system

1. [Brother_TC225.ini](../Brother_TC225.ini) registers `M6` as a Python remap,
   selects `atc/toplevel.py`, and uses fixed-pocket tool-table mode.
2. [Brother_TC225.hal](../Brother_TC225.hal) sources hardware, I/O, motion, HMI,
   and finally [startup.hal](startup.hal).
3. Hardware HAL loads the Mesa driver, ordinary logic components, and the
   ClassicLadder realtime component. I/O HAL connects CSV terminal assignments.
4. ATC [startup.hal](startup.hal) reads `[ATC]BACKEND` from the main INI and
   sources exactly one complete implementation.
5. [backends/modules.hal](backends/modules.hal), the default, loads the three
   custom components and uses [rotation-interface.hal](rotation-interface.hal),
   [generated-values.hal](generated-values.hal), and [carousel.clp](carousel.clp).
6. [backends/stock.hal](backends/stock.hal) instead loads standard LinuxCNC HAL
   components and [stock/carousel.clp](stock/carousel.clp). It publishes the
   same request, feedback, coolant, probe, tool-change, and direction signals.
7. Either backend replaces the same earlier pump, probe, program-stop, and
   tool-prepared connections. Because only one file is sourced, each replaced
   consumer and every physical direction signal has one writer.

The final added function order is:

```text
Existing input/motion/HMI functions
    -> ATC permission
    -> ATC cycle
    -> coolant selector NOT and two valve AND gates
    -> ATC rotation guard
    -> ClassicLadder refresh
    -> Mesa write
```

That order describes the module backend. The stock backend evaluates encoder,
target, Z, speed, and aggregate-permission adapters first; refreshes its larger
ClassicLadder program; then evaluates the independent target/decel latch,
direction agreement, coolant selector, and final CW/CCW gates before Mesa
write. See [backends/README.md](backends/README.md) for the side-by-side split.

The guard sees the previous ladder output when it runs, since ladder refresh
follows it. A new ladder authorization therefore reaches the guard on a later
servo update. However, target-code/decel detection inside the guard can remove
CW/CCW in that guard update without waiting for ladder refresh. Mesa write then
receives the updated command. Other fault paths can have additional updates
of latency as signals propagate; this ordering is not a promise of zero latency
for every fault, nor of instantaneous mechanical stopping.

### The request/feedback handshake

The remap sends requests using reserved LinuxCNC motion I/O channels. These
channels are internal ATC communication, not spare operator outputs.

| Remap command | Motion pin / HAL signal | Meaning |
| --- | --- | --- |
| `M64 P0` / `M65 P0` | `motion.digital-out-00` / `atc-cycle-request` | Start/end whole cycle |
| `M64 P1` / `M65 P1` | `motion.digital-out-01` / `atc-approach-request` | Select ATC switch for probing |
| `M64 P2` / `M65 P2` | `motion.digital-out-02` / `atc-rotation-request` | Request carousel indexing |
| `M64 P3` / `M65 P3` | `motion.digital-out-03` / `atc-restore-request` | Request coolant restore and return phase |
| `M68 E0 Qn` | `motion.analog-out-00` / `atc-requested-position` | Transfer physical target ordinal 1–10 |
| `M66 P0 L3 Q10` | `motion.digital-in-00` / `atc-oriented` | Wait up to ten seconds for orientation |
| `M66 P1 L3 Q12` | `motion.digital-in-01` / `atc-rotation-verified` | Wait up to twelve seconds for verified indexing |

Do not reuse these channels for other program functions. The remap also checks
named HAL feedback after stages; merely finishing a motion command does not
prove that the changer is ready for the next stage.

`self.execute(...)` submits interpreter commands. Yielding
`INTERP_EXECUTE_FINISH` lets LinuxCNC execute/synchronize the pending work before
the remap continues its checks. Axis trajectories remain LinuxCNC motion's job;
none of the three custom components generates axis steps or jog commands.

### Worked example: changing to tool 6

Assume tool 6's tool-table entry is `P4`, and pockets.csv maps pocket 4 to
position 4. The target is **position 4**, even though the program requested T6.
With the current table, its raw sensor code is `0110` (decimal 6).

1. The remap consumes the M6 X/Y words so they do not create an extra implicit
   modal move. Preview execution returns without operating the changer.
2. Runtime validation checks the selected tool/pocket, settings, Z envelope,
   homing, and cycle-ready feedback. Wear records cannot be change targets.
   Same-block G codes, additional axis words, and active cutter compensation
   are rejected.
3. It clears prior request bits, sends target position 4, issues spindle stop,
   and selects millimetres, absolute coordinates, and feed per minute internally.
4. Raising cycle request captures whether manual or program flood coolant was
   requested. The cycle component inhibits the pump. The remap moves Z to
   ordinary machine home with `G53 G0`; orientation can be requested once the
   spindle is stopped. Cycle start must be at/below ordinary home and outside
   the ATC home/area switches.
5. It waits for orientation feedback and verifies normal-home position.
6. Raising approach request selects `atc-zero-switch` as the motion probe.
   `G38.2` approaches the finite Z search endpoint at the ATC feed. Optional
   X/Y words participate in this coordinated move in the active work system.
7. Probe trip stops the coordinated move, including X/Y. The remap deselects
   the ATC probe and finishes any specified X/Y destinations at the reached Z.
   Rotation requires both ATC home and area inputs plus motion in-position.
8. Raising rotation request lets the guard latch the target and shortest
   direction. Ladder authorizes rotation while permissions remain valid.
   At target code AND decel, the guard latches a stop and removes direction
   commands. Ladder waits for settling and verifies the code and decel.
9. After verified rotation, rotation request is removed and restore request
   raised. The cycle component retains successful-rotation state, permits
   return, and restores the saved pump state. The selected coolant valve follows
   that final pump command.
10. Z returns to ordinary machine home at the ATC feed, with orientation held.
    Completion requires normal-home position, motion in-position, and ATC area
    inactive. Tool acknowledgment additionally requires the actual iocontrol
    tool-change request.
11. The remap calls `CHANGE_TOOL`, updates interpreter bookkeeping, clears the
    cycle/restore requests, and restores the caller's units, distance mode,
    feed mode/value, and modal motion on success. It does not restart the
    spindle or automatically apply the tool's wear record.

Optional X/Y destinations are absolute in the active work system even if the
caller used G91. Omitted axes retain their position. The probing Z endpoint is
converted from machine coordinates using work, G92, and tool-length Z offsets
because this implementation does not use G53 with G38.2.

### Inside the permission component

All ten inputs must be true and the watchdog must be clear:

| Component input | HAL signal |
| --- | --- |
| 00 | `estop-ext` |
| 01 | `mcc-power-ok` |
| 02 | `servo-enable-command` |
| 03 | `spindle-drive-enable-output` |
| 04 | `alarm-all-ok` |
| 05 | `alarm-monitor-enable` |
| 06 | `spindle-drive-ready` |
| 07 / 08 / 09 | `x-is-homed` / `y-is-homed` / `z-is-homed` |

This produces `atc-base-permitted`. It does not reset the safety controller,
enable the machine, or bypass an interlock. The Servo/MCC sequence is separately
documented in [enable-sequence.md](../docs/enable-sequence.md). Its four drive
healthy signals, including 7I76 input 29 for the spindle, are active-high.

### Inside the cycle component

The cycle component runs on every servo update. Its retained variables include
the saved pump request, latched target, completed-rotation flag,
completed-cycle flag, and latched fault.

| Feedback/output | Main conditions in the current code |
| --- | --- |
| `cycle-ready` | Base permission, no active request, no latched fault |
| `at-normal-home` | Finite Z feedback within home tolerance and motion in-position |
| `at-change-position` | ATC home AND ATC area AND motion in-position |
| `oriented` | Active permitted cycle, stopped spindle, orientation feedback |
| `rotation-permitted` | Active cycle, oriented, at change position, approach request off |
| `return-permitted` | Active cycle, oriented, completed rotation, rotation request off |
| `cycle-finished` | Return permitted, restore request, normal home, ATC area off |
| `tool-change-ack` | Cycle finished AND iocontrol tool-change request |

Stopped spindle currently means no spindle-on command and speed magnitude no
more than `0.05` rev/s (3 RPM). Normal-home tolerance defaults to `0.05` mm.
These are software thresholds, not proof of mechanical orientation accuracy.

The component selects the ordinary probe outside the ATC approach. During the
approach it selects the ATC home switch. Coolant button presses are inhibited
during an active/faulted cycle. The saved coolant state is a boolean pump
request, not a snapshot of all possible coolant modes or the flood/gun selector.
The selector remains a separate HMI signal; M7 mist is not part of this path.

### Inside the rotation guard and ClassicLadder

The guard looks up the four-bit raw sample in the ten-entry code table. On the
rising rotation request it latches the target, its raw code, and direction.
Position numbers increase CCW. For example, from position 1 to 10, CW is one
pocket and CCW is nine, so CW is selected. A five-pocket tie selects CCW.

If the current position already equals the target, no direction is commanded;
decel must be present or the request faults. The normal M6 stages still run;
there is no general same-tool early return.

The guard checks table validity, permission, target changes, target-code changes,
and ladder faults. Once target AND decel has been seen, its stop flag remains
latched until rotation request drops, so a bouncing sensor cannot restart it.
An unmapped current code prevents starting a rotation. During travel, an
unmapped sample is not itself an immediate guard fault; settled validation and
the overall timeout provide later checks. This distinction matters when
reviewing encoder transition behavior.

ClassicLadder's actual interface is:

| Ladder point | Signal | Meaning |
| --- | --- | --- |
| `%I0` | `atc-rotation-request` | Index request |
| `%I1` | `atc-rotation-permitted` | Cycle permits indexing |
| `%I2` | `atc-rotation-hit` | Guard's latched stop |
| `%I3` | `atc-target-match` | Current code matches target |
| `%I4` | `atc-rotation-guard-fault` | Guard fault |
| `%I5` | `atc-tool-decel` | Physical decel input |
| `%Q0` | `atc-ladder-rotate` | Authorize guard to command a direction |
| `%Q1` | `atc-rotation-verified` | Settled position verified |
| `%Q2` | `atc-rotation-fault` | Ladder fault |

The generated rungs reset fault/completion when request drops, latch permission
loss or guard faults, enforce a ten-second rotation deadline, wait for settling
after guard stop, and then check target match and decel. They expose rotation,
verified, and fault outputs. See [build_ladder.py](build_ladder.py) for each rung's
human-readable label and timer definitions, and [carousel.clp](carousel.clp) for
the generated project. Edit the generator for lasting ladder changes;
regeneration overwrites direct edits to carousel.clp.

### Failures and recovery boundaries

The cycle component latches faults for conditions including lost base permission,
interpreter becoming idle during the request, manual stop, invalid/changed target,
rotation fault, or loss of orientation during approach/rotation/restore. After
verified rotation, a changed carousel position also faults the return phase.

A fault inhibits the component's cycle permissions, orientation command, and
coolant output, and requests program stop. The rotation guard gates CW/CCW
through its own permission/fault checks. Remap errors attempt to clear request
bits, but that cleanup is best effort; the realtime logic is not dependent on
Python successfully completing that exception handler.

A failed cycle does not automatically lower Z, retry rotation, or restore a
previously running pump. The cycle fault clears only with cycle request low
and the machine disabled. Clearing a software fault does not establish that
the tool is mechanically seated or the carousel position is safe. Physical
recovery needs an operator procedure. Modal restoration on failure is also
not the same as the successful return path; inspect machine/interpreter state
before resuming.

ATC FREE remains without an automatic writer, in accordance with the operator's
maintenance-only free-wheel description. The Z brake/HOLD wiring is a separate
drive-side commissioning item. No software component here controls that brake.

### Files to edit, build, and inspect

| File | Purpose / when to change it |
| --- | --- |
| [pockets.csv](pockets.csv) | Measured raw codes and pocket/position mapping |
| [settings.ini](settings.ini) | Coordinates, feed, direction convention |
| [sequence.py](sequence.py) | Ordered motion stages and request commands |
| [remap.py](remap.py), [toplevel.py](toplevel.py) | Interpreter entry, validation, waits, bookkeeping |
| [startup.hal](startup.hal) | Sources the single backend selected by the main INI |
| [backends/modules.hal](backends/modules.hal) | Original custom-module wiring |
| [backends/stock.hal](backends/stock.hal) | Generated stock HAL/ClassicLadder wiring |
| [backends/README.md](backends/README.md) | Selection, responsibility split, and review notes |
| [rotation-interface.hal](rotation-interface.hal) | Guard/ladder/physical-direction wiring |
| [tc225_atc_permissive.comp](tc225_atc_permissive.comp) | Aggregate permission calculation |
| [tc225_atc_cycle.comp](tc225_atc_cycle.comp) | Whole-cycle state and auxiliary output logic |
| [tc225_atc_rotation.comp](tc225_atc_rotation.comp), [rotation_guard.h](rotation_guard.h) | Position lookup and output guard |
| [build_ladder.py](build_ladder.py) | Source for generated ladder rungs/timers |
| [prepare_profile.py](prepare_profile.py) | Validate integration and regenerate both backend profiles |
| [build_components.py](build_components.py) | Compile the three loadable modules |
| [../docs/io/tc225-signals.csv](../docs/io/tc225-signals.csv) | Physical Mesa terminal assignments |

From the repository root, this regenerates data without starting LinuxCNC:

```sh
python3 atc/prepare_profile.py
```

Keep settings, generated values, and the main INI Z limits consistent. Python
reads settings/map files at runtime while realtime parameters are loaded at
startup; changing only one side while running can make them disagree.
`Z_ATC_SWITCH` is a configuration reference checked against the envelope; the
actual stop is triggered by the physical switch and bounded by `Z_SEARCH_END`.
The ATC area input is a rotation/position condition in the current code; it
does not dynamically change approach speed. The entire probe approach uses
`Z_ATC_FEED`.

Building on a host with the matching LinuxCNC development tools:

```sh
python3 atc/build_components.py --output atc/build
```

The helper also accepts `--dev-root` for matching development packages extracted
outside the system installation. Install instructions are above. Source edits
to `.comp` files or included C headers require rebuilding and installing the
modules. HAL/Python/UI edits require no module compilation. Encoder/ladder data
changes require regeneration and reviewed reload/startup. Updating this README
requires neither. None of these offline commands is an instruction to restart
the machine automatically.

### How to read diagnostics

Trace the first missing condition rather than forcing downstream pins:

1. Check physical status inputs and the watchdog, then `atc-base-permitted`.
2. Check `atc-cycle-ready` and `atc-cycle-fault` before considering a cycle.
3. During orientation/approach review, compare request bits with `atc-oriented`,
   `atc-probe-selected`, and `atc-at-change-position`.
4. For rotation, compare requested/current position, permission, ladder rotate,
   guard hit, target match, verified, and fault.
5. For completion, compare return permitted, normal home, cycle finished, and
   the iocontrol tool-change handshake.

Read-only examples when an operator has already started an appropriate session:

```sh
halcmd show sig 'atc-*'
halcmd show pin 'tc225-atc-*'
halcmd show pin 'classicladder.0.*'
halcmd show thread
```

The ATC page's Carousel Position is the mapped physical ordinal, with raw code
shown separately. The tool number is a different identity. A correct display
is useful evidence of signal interpretation, but it does not validate output
wiring or mechanical completion.

### What testing establishes

The offline tests cover settings/map validation, all pocket-pair directions,
remap command order and feedback barriers, tool/pocket bookkeeping, cycle-state
logic, generated artifacts, and GUI rendering with fake HAL. Isolated HAL
fixtures additionally exercised module loading/function order and the actual
ClassicLadder runtime. See [the profile harness](../tests/atc_hal_profile/README.md)
and `tests/check_atc_*.py` / `tests/check_atc_rotation.c`.

These checks do not constitute a full powered M6 test. In particular, static
HAL checks do not validate Servo/MCC timing behavior, and mock inputs cannot
prove contact polarity, brake behavior, orientation mechanics, clearances,
encoder transitions, or stopping distance. The commissioning section below
remains part of the work needed before relying on automatic changes.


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
