# Brother TC-225 portrait QtVCP screen

`Brother_TC225.ini` selects `qtvcp -g 1080x1856+0+64 brother_tc225`.
The former starter UI has been replaced. The `.ui` file supplies the main
window; the handler builds the portrait layout with Run, Edit, MDI, Macros,
ATC, Tools and Diagnostics tabs. This is the active operator interface.

The screen uses the Breeze Dark palette and the built-in touch keyboard on
Edit, MDI, Macros and Tools. Run uses the lower area for the loaded program;
ATC uses the full remaining height. The × button closes the application.

The bottom-right footer shows signed servo jitter and peak absolute jitter in
microseconds. `tc225-hardware.hal` runs the standard `timedelta` component,
named `servo-timing`, first in the servo thread. The GUI reads `current-error`
and `jitter` at 5 Hz and converts nanoseconds to microseconds. Peak jitter is
captured in realtime from HAL startup, including before the GUI opens, and
resets when HAL restarts. It is not a GUI-sampled maximum. Timing remains
visible during Mesa watchdog faults; absent timing pins show unavailable.
This measures servo interval error, not Ethernet round-trip latency. The
component has no machine-control connections; ClassicLadder is uninvolved.

## Machine status and coordinates

The handler reads LinuxCNC `Status` and HAL; missing values display unavailable.
E-stop is the LinuxCNC task E-stop state, MCC is separately sensed input 17,
and homed means all three joints homed. Machine, work-coordinate (Absolute),
local Relative and distance-to-go columns use `Status.get_position()`.
All readouts use this machine's mm configuration. Zero rel. only resets a
local display baseline. Axis encoder channels 00–02 remain diagnostic; they
have not been substituted for the configured motion feedback.

S uses encoder 03's `spindle-vel-fb-rps` times 60. F uses current velocity times
60. W uses LinuxCNC's G5x index. Override percentages are LinuxCNC's actual override states;
physical knob BCD contacts are shown individually in Diagnostics until the
knob-position decoding is commissioned.

## HMI buttons and physical signals

Touch requests are HAL output pins, initialized FALSE. `custom_postgui.hal`
links them to `tc225-hmi.hal`. OR components combine each touch request with
its existing physical input before the existing debounce, toggle and cycle
logic. A touch creates a 150 ms request; navigation and text keys create none.
Machine-off reset behavior, Cycle Stop priority, and single-block selection
remain in HAL. No MCC or servo-enable request exists in this screen; the
physical Servo Enable button and its HAL sequence own those commands.

| Button | Physical 7I84 input | GUI pin suffix | Status signal / physical LED output |
|---|---|---|---|
| 1 Auto | 16 | hmi-request-1 | hmi-button-1-led / 08 |
| 2 Jog mode | 17 | hmi-request-2 | hmi-button-2-led / 09 |
| 3 MDI | 18 | hmi-request-3 | MDI-mode / 10 |
| 4 Optional stop | 19 | hmi-request-4 | hmi-button-4-led / 11 |
| 5 Work light | 20 | hmi-request-5 | work-light-enable / 12 |
| 6 Flood/gun selector | 21 | hmi-request-6 | coolant-washdown-selected / 13 |
| 7 Single block | 22 | hmi-request-7 | single-block-selected / 14 |
| 8 Coolant pump | 23 | hmi-request-8 | coolant-pump-on / 15 |
| Cycle Start | 12 | cycle-start-request | cycle-start-led / 04 |
| Cycle Stop | 13 | cycle-stop-request | cycle-stop-led / 05 |

Full pin prefix is `brother_tc225.`. Output LEDs indicate commanded state,
not independently sensed operation. Flood/gun OFF means flood selected;
ON means washdown gun selected. The selected physical valve is enabled only
while the final coolant-pump command is ON. A physical mode
transition selects the appropriate page once; browsing tabs alone does not
change machine mode. Diagnostics includes a read-only enable-chain diagram.
Its ON/OFF text is command or status state, its borders show mapped feedback,
and a neutral border means no dedicated feedback exists. The Servo Enable LED
is blue when active and has no redundant ON/OFF suffix. Alarm Reset is neutral
when off and green when active; Machine Homed appears before Machine Ready.

Diagnostics inventories every assigned `tc225-io.hal` entry, using its actual
net (including inverse limit inputs and shared LED signals), and shows board,
connection, signal and state. State cells are green for ON and red for OFF;
unavailable and numeric values remain neutral. Hover reveals the exact Mesa pin. It also lists
7I85 encoder position/count/velocity and discovered 7I73 input/encoder pins.
The live check on 2026-09-06 resolved 206 entries without missing signal names.
That session also logged realtime delays, watchdog trips and Smart Serial
communication failures, so it does not validate fresh physical feedback or
hardware reliability. The Mesa filter shows watchdog, serial port state and
fault count. A tripped or unreadable watchdog suppresses field readouts and
disables touchscreen requests except Cycle Stop. This is a GUI availability
check, not a replacement for realtime interlocks; it never resets the watchdog.
Smart Serial port state and fault count are displayed as raw diagnostics;
a clear watchdog alone does not prove that remote-board communication is healthy.
Robot
and stack-light outputs with no driving logic still show their HAL command
level; displaying them does not supply a command source.

The bottom-left footer displays the latest LinuxCNC status error received by
QtVCP. Before any message it reads `LinuxCNC: no recent messages`; it no longer
shows the obsolete ATC/drive-enable commissioning note.

## Program, tools and macro variables

Run uses the standard QtVCP GCodeGraphics widget for the loaded program.
`[DISPLAY] ENABLE_OPENGL = 1` enables the viewer. For graphics diagnostics,
setting it to `0` prevents creation of that widget and disables its view
buttons. Changes take effect on the next LinuxCNC launch. Program text,
editing, HAL mappings and timing settings are unaffected by this switch.

Comparison on 2026-09-06: with OpenGL disabled, startup peak jitter was
61.995 µs and the watchdog was clear. The navigation-only test reproduced a
fault within two seconds: peak jitter 71,459.314 µs, maximum servo interval
72,959.314 µs, watchdog TRUE, Smart Serial fault count 209 / state 10, and
Ethernet packet-error-total 0. The dominant function execution peak was again
within `hm2_7i76e.0.read`. MCC command/feedback and all ten GUI requests stayed
FALSE at the test checks. The test stopped at the fault and did not reset it.
This shows that the toolpath viewer is not required to reproduce the fault;
it does not distinguish broader graphics, scheduling, firmware or network
driver stalls. The viewer was re-enabled at the operator's request on 2026-09-07.
Edit supports Open, Close, Save, Save As, Undo, Redo, recovery and recent files.
Load into LinuxCNC explicitly calls `ACTION.OPEN_PROGRAM` while idle. Open
alone edits a local file. Run text is an independent snapshot of the loaded
program; dirty edits never replace it. External disk changes suppress line
highlighting until the program is explicitly reloaded. Saving over the active
program is blocked during execution, including a check after dialogs. Program
saves preserve the previous bytes in backups and use atomic replacement.

The keyboard is reparented into the file dialog while it is open, so touch
entry remains available. Enter never executes an MDI line. MDI Execute uses
`ACTION.CALL_MDI` only with idle interpreter, machine ON, confirmed MCC and
all joints homed. This is an operator command, not a machine sequence.

Tools shows Tool (T), Pocket (P), Description, Length (Geom), Length (Wear),
Diameter (Geom), and Diameter (Wear). Tool (T) and Pocket (P) are centered,
Description expands and is left-aligned, and the four offsets are right-aligned,
including headers and editors. Geometry uses native Z/D in Tn; wear uses native
Z/D in T(n+10000). Tool and pocket numbers must each be unique; saving or
applying a table with duplicate pocket assignments (for example, T1 and T6 in
P4) is rejected with an explanatory error.
All four offsets display three decimal places in G21 mode and four in G20
mode, including trailing zeroes. QtVCP's metric-mode status selects the display
units; the footer identifies them. Inch/mm edits convert to the native units
from `TRAJ.LINEAR_UNITS` before storage. Formatting and unit changes preserve
unmodified offsets at full precision; opening and accepting a rounded editor
does not round the underlying value. Tool numbers and descriptions are unaffected.
The companion record is merged into the same visible row. Saving creates
zero-valued wear records where none exist; blank wear cells also mean zero.
Renumbering a tool renumbers its companion, and removing it removes both.
Existing native P assignments, other axis offsets and wear comments are
preserved. New records receive unused P values in the supported slot range.
This does not change toolchanger mode or apply offsets to the current program.

The editor reserves T0–9999 for geometry and T10000–19999 for wear. Orphan
wear records and tool numbers outside those ranges are rejected with a visible
message rather than dropped. The native 1000-record limit permits 500 complete
pairs. The live `tool.tbl` is not modified until Apply to machine is confirmed.

Storage convention alone does not activate wear compensation. `M6` uses the
production ATC remap; programs must use `G43 Hn` followed by
`G43.2 H(n+10000)` to apply the paired wear record, with `G49` before changing
tools. The ATC remap does not apply the companion wear record automatically. See
[`docs/tool-wear-offsets.md`](../../../docs/tool-wear-offsets.md) for the
programming pattern and safe verification steps.
Save tool table preserves local edits. Apply to machine requires an explicit confirmation,
idle/disabled machine, MCC feedback OFF and zero spindle speed. It backs up
the live table, detects outside changes (including random changer pocket
updates), writes atomically and calls `ACTION.RELOAD_TOOLTABLE`. Legacy drafts
with an unverifiable source must be reconciled by Reload machine before apply.

Macros shows and edits the LinuxCNC parameter table. The table includes local
variables #1–#30, non-persistent variables #100–#199, and persistent variables
#500–#999. Filter buttons select one range or all ranges. The table uses three
side-by-side variable/value pairs to fit the portrait display. Double-click a
value to edit it; the handler validates the number
and submits a parameter assignment through the normal idle/enabled/homed/MCC
gate before writing it through LinuxCNC MDI. The variable-number column is
fixed. LinuxCNC builds without a parameter array are seeded from the configured
`PARAMETER_FILE` for persistent values and retain cached values for edits.

## ATC and unfinished hardware commissioning

ATC presents the four observed input bits 11–14 as a raw code. It only rotates
and highlights the physical carousel after that raw value is found in the
measured `atc/pockets.csv` table. An invalid or incomplete table reports that
the position map is unavailable. The production table contains the
operator-provided ten-position Gray-code sequence. LinuxCNC's tool number is
displayed separately; it is not assumed equal to a raw code or physical pocket.

Home input 08 and tool-change input 09 drive the Z reference indicators, home
below tool change. Machine Z is shown numerically. Without verified reference
coordinates the drawing is a switch schematic, not calibrated travel.
The presentation widget supports calibrated travel/reference coordinates for
future commissioning; none are invented here. Decel, zero/area, CW/CCW/free,
drive-ready, at-speed and accurate-stop signals are displayed directly.

The production HAL, Python M6 remap, realtime components, and generated
ClassicLadder program provide the ATC sequence. Call Tool and Z-position GUI
buttons remain disabled until physical ATC commissioning is complete; normal
programmed changes use `Tn M6` with optional X/Y destinations. The former Mesa
Z-brake-release assignment was removed because the planned replacement is the Z
servo drive's HOLD interface. Its wiring, polarity, parameters, and fail-safe
behavior still require physical commissioning. Raw lube and drive-fault contacts can be inspected in Diagnostics;
polarity is not inferred into a new safety interlock.

## Validation

`python3 tests/check_portrait.py` exercises the installed QtVCP loader, real Qt
layout/keyboard and fake status/HAL. It never starts LinuxCNC or loads Mesa.
Live startup and tab-navigation were additionally checked with all touchscreen
request pins FALSE, 7I76EU output 00 FALSE and MCC input 17 FALSE. No machine
action buttons were exercised on hardware. Powered operation remains an
operator commissioning task.
