# Portrait pyVCP starting GUI

Launch from the project directory:

```sh
/usr/bin/python3 pyvcp/portrait.py
```

This is a standalone, offline design preview, using LinuxCNC's installed
`vcpparse` and actual pyVCP XML widgets. A small Tk launcher supplies navigation,
a notes entry and an embedded touch keyboard. It does not create a HAL
component, allocate pins, open a LinuxCNC command channel, or load the machine INI.
Attempts to add HAL-pin widgets are rejected by the offline component adapter.
The live configuration now selects the QtVCP port of this portrait design.
See [the active screen documentation](../qtvcp/screens/brother_tc225/README.md).
The descriptions below apply to this standalone Tk design preview only.

The configured XFCE top panel is 64 pixels: panel-1 size=64, nrows=1,
position p=6;x=540;y=32, with struts enabled. Source:
`~/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml`.
The launcher reads that size at startup, with a 64-pixel fallback.
The borderless window occupies 1080x1856 at +0+64. the × exit button exits.
Escape returns focus to the window; the keyboard stays visible.

The embedded keyboard is visible only on Edit, MDI, Tools, and Setup. Its dedicated 450-pixel
area shows program text on Run and stays empty on Diagnostics; ATC expands
to the bottom of the screen, keeping the layout fixed
and reserving space for future information. Setup notes support the embedded keyboard. `123`
switches to numeric keys; `ABC` returns to text. Both layouts occupy the same area.
Touch Operator notes in Setup, an editable Tools cell, or the MDI command field
to choose the keyboard target.
Shift applies to the next character. Backspace removes selected text or the
preceding character; arrows and End move the cursor. Enter inserts a newline in Operator notes; in single-line fields it never
executes anything. The MDI page's separate Execute (Simulate)
button records the entered line in local history; no interpreter is invoked.

The palette follows Breeze Dark (#232629 background, #31363b cards, #eff0f1 text)
with Brother blue #0E5AA7 accents. Unknown states are shown explicitly rather than
presenting zero positions, green ready indications or simulated operating values.

Pages cover program/preview, setup/offsets, ten selectable tools arranged counter-clockwise around a circular dial, future
ATC sequence/recovery, and machine/operator-panel diagnostics. Physical cycle
start/stop, override knobs, coolant, washdown, light, E-stop and power are planned
as status sources. Tool calls and Z-position requests are simulated locally; no machine actuation is implemented.

## Future integration

Keep these XML files as the presentation starting point. Real positions, units,
work offsets, homing, spindle and interpreter state need an explicitly designed
LinuxCNC status bridge. Physical indicators need verified HAL input mappings.
Tool pockets must distinguish pocket number from tool number; ATC sequence,
interlocks and recovery belong in ClassicLadder/HAL, not the launcher.
Review each affected signal path before connecting it. This preview is not a
replacement production LinuxCNC frontend; the central viewer currently renders interactive sample 3D geometry, not loaded
G-code. File execution, applying draft tool edits to LinuxCNC and actual MDI execution remain future integration.

## Operator review

Open this preview independently of LinuxCNC. Check all four tabs, readability,
touch targets, entry typing with both keyboard layouts, MDI simulation, tool selection, and the × exit button. Unknown
indicators should stay unknown regardless of what is typed. No machine power or
motion is required for these checks.

## Display architecture

`portrait.py` hosts the pyVCP XML panels and embedded keyboard. `display_widgets.py`
adds the local position table, interactive 3D canvas and circular turret graphic.
`run.xml` supplies grouped run status labels. The prominent top status strip
uses `MachineStatus.set_state`; unknown states are neutral, E-stop active/power
off/not homed are red with yellow outlines, and their opposite states are green.
Mode is bold orange. `status.xml` is the earlier unused strip. Setup and diagnostics
remain static pyVCP panels. `tools.xml` is the earlier unused text mockup.

The central 3D view uses orthographic projection of sample XYZ wireframe geometry.
Drag to orbit, use +/− to zoom, and choose Top or ISO for standard views. It is an
illustration, not the machine envelope, loaded toolpath or an execution simulation.
The ATC simulator starts with tool 01 at the bottom spindle position. Tool and
pocket numbers are 1:1 for this mockup; they must be separated when integrating a
real tool table. Numbers increase counter-clockwise. Tap a tool to highlight it,
then Call Tool to animate the shortest rotation to the bottom. Selection and tool
calls are locked during animation. `set_loaded_tool` accepts a future verified
indexed-position update and cancels any running animation. Z - Home Pos and
Z - Tool Chg. Pos record named simulation requests only; no unverified Z coordinate
is assumed. Neither calls, Z requests nor MDI history access LinuxCNC or HAL.

DRO columns are Machine, Absolute (active work coordinates), Relative (local
measurement), and To go. All start unknown. The work offset appears in parentheses below Absolute; `set_work_offset`
updates that caption, with (—) until known. The read-only `set_positions` hook
accepts three vectors in a consistent display unit. Relative uses machine position
minus a local baseline, so changes to work offsets do not change its measurement.
Each Zero rel. button changes only its axis baseline in GUI memory and is disabled
until position data exists. Baselines are session-only; no work offsets, LinuxCNC
parameters or machine commands are written. A future bridge must handle units and
coordinate-reference changes consistently before supplying data.

The removed bottom “XFCE 64px” text was a diagnostic label, not a second panel.
Only the actual top panel is reserved outside the application.

## Validation performed

Rendered all six pages and checked that each fits above the permanent 450-pixel
keyboard ending at screen y=1920. Verified positive/negative/unknown status colors,
work-offset caption updates, and MDI field targeting. Enter did not execute; the
separate simulation button added only a local history line. Verified counter-
clockwise tool ordering, selection, disabled Call Tool before selection, animated
indexing, and the selected tool ending at the lowest position. Both Z buttons
produce local request messages. Inspected the resulting portrait layout. These
checks used synthetic data only and sent no machine commands.

## Tools editor

The ATC page contains the carousel and a horizontal row of Call Tool / Z-position
buttons above the carousel. The separate Tools page uses native LinuxCNC fields: Tool # (T), Pocket
(P), Description (semicolon comment), Z Offset, and Diameter (D). The user chose
native fields instead of separate Fanuc geometry/wear columns. Values are in this
configuration's machine units, millimeters; D is diameter, not radius.

The editor reads `pyvcp/tool_table.draft.tbl` when present, otherwise the existing
`tool.tbl`. Eight rows are shown at a time, with arrow paging and Go to row for
all 1000 row slots. Tool numbers are editable and need not match row numbers;
for example a tool numbered 99999 can occupy any row. Pockets are 0–1000, with
0 reserved for the spindle. Both tool and pocket numbers must be unique. Blank
rows are omitted on save; clearing every visible field deletes that row. Z and D
can be blank (native optional fields). Extra native fields such as X/Y offsets
are retained when editing a row even though they are not displayed on this mill
page. Standalone source comments are not retained; tool descriptions are.

Tap a field to direct the keyboard to it. Save Draft validates and writes native
text atomically to `pyvcp/tool_table.draft.tbl`; it never modifies `tool.tbl` or
reloads LinuxCNC. Edits survive tab changes and paging but require Save Draft to
survive application exit. Invalid values, duplicate numbers, and an unreadable
source file block saving. Geometry/wear merging is not implemented or needed for
this native editor.

Capacity reference: the installed Python module reports LinuxCNC 2.9.10.
[That release's emctool.h](https://raw.githubusercontent.com/LinuxCNC/linuxcnc/v2.9.10/src/emc/nml_intf/emctool.h)
defines CANON_POCKETS_MAX=1001, including the spindle slot. The
[native tool-table documentation](https://linuxcnc.org/docs/stable/html/gcode/tool-compensation.html)
describes T, P, axis offsets, D, and comments. This is a 1000-entry capacity limit,
not a maximum tool-number value.

Validation covered 1000-entry parsing, high tool numbers, native read/write
round trips, additional-field preservation, onscreen keyboard editing, reaching
row 1000, and draft saving in a temporary directory. Invalid edits left the saved
file unchanged. Rendered all six pages and checked the ATC buttons are to the
right of the carousel and vertically ordered. Live tool.tbl remained unchanged.

Operator notes is an eight-line, word-wrapped text box inside Setup, with a
scrollbar for longer notes. Notes save automatically after 750 ms without edits
and on normal exit, and reload on startup. The keyboard cannot edit a hidden notes box.
Multiline editing, selection replacement, newline deletion, scrolling, and MDI
isolation were verified on the portrait desktop.

## Program views and active rates

The position table includes a bottom readout row on all tabs: S (spindle RPM),
F (feed mm/min), and W (active work offset in parentheses). `Portrait.set_rates(spindle_rpm, feed_mm_min)` is a future
read-only status hook; unknown readings
remain dashes. No spindle/feed commands or physical feedback connections are made.

Run uses the lower 450-pixel area for a read-only Auto Program text view. Edit,
immediately next to Run, shows the same program text with the embedded keyboard.
Open selects a plain-text program; Close clears the active editor buffer without
deleting its source file; Save writes the selected file; Save As chooses a new file.
Undo and Redo affect the editor. Unsaved text is marked in both views,
and opening another file or exiting asks before discarding it. These files are
not loaded into LinuxCNC or executed. The 3D illustration remains independent.

Open and Save As use an embedded touch browser with folder navigation, a typed
path, and the 12 most recent programs. Its fields use the existing keyboard.
Files with `.ngc`, `.nc`, `.tap`, `.gcode`, and `.txt` extensions are listed;
other file names can be entered directly.

Before overwriting a program, Save creates a timestamped copy of its original
bytes. Saves replace the destination atomically. If a loaded file changed on disk,
the editor asks before overwriting it. Unsaved edits get a recovery snapshot after
750 ms without edits; Recover restores that snapshot into the editor. Normal exit
offers to keep or discard unsaved edits, or cancel closing. Recovery does not save
over the source program and is limited to one editor buffer. A successful program
save clears the snapshot; a new edit replaces it.

Notes, recent paths, recovery, and `backups/` live in `pyvcp/.state/`, excluded
from Git. Backups are retained until manually removed. Set `BROTHER_GUI_STATE_DIR`
to use another local directory (also useful for isolated tests). Abrupt termination
may lose edits made within the autosave delay. Run GUI storage checks with
`python3 pyvcp/check_qol.py` on a graphical desktop; they use temporary files only.

`ProgramEditor.set_active_line` accepts a one-based source line for future status
integration, highlights it and scrolls it into view. Until supplied, the running
line stays unknown. Editing invalidates the previous line mapping; dirty text is
never presented with an execution-line highlight. Live integration must link the
selected file and status line to the same program revision and distinguish editor
buffers from the interpreter's executing program before enabling machine use.

Validation: rendered all seven pages with the correct lower panel; opened a
temporary program, checked shared text and read-only Run state, applied a synthetic
line highlight, edited with the keyboard, verified highlight invalidation, and
saved the changed file. Tested rate caption updates. No G-code was executed.

ATC tool circles now use up to a 50-pixel radius, with spacing maintained between
adjacent tools. A spindle-height graphic directly beneath the carousel, aligned with the
bottom loaded tool, moves vertically
and has separate horizontal Home and Tool change reference lines. The existing Z
buttons animate this graphic locally using schematic positions with Home below
Tool change, matching the operator-confirmed physical arrangement; no machine Z
coordinates are assumed. The reached reference is highlighted in green.

`SpindleHeight.set_position(z, home, tool_change)` is a future read-only hook for
verified Z feedback and reference values in the same coordinate system and units.
It maps increasing Z upward and handles either ordering of the two references.
Unknown data displays Z —; the current display tolerance for reaching a reference
is 0.01 units. This is an indicator only, never an interlock or sequencing input.
Vertical travel requires Z feedback, not the spindle's rotary encoder angle.
Verified both reference orderings, button animations, circle sizing and layout.

ATC uses the full remaining screen height, including the former keyboard area.
Its three action buttons sit horizontally above the centered carousel and aligned
Z-position graphic. Other tabs restore their normal lower panel on selection.

The carousel is raised 40 pixels within its canvas to tighten the gap below the
button row. The Z guide is labeled Z+ at its upper end. Schematic Tool change and
Home markers now lie at 15% and 32% of the guide respectively, leaving most of the
vertical guide below Home for travel. The simulation buttons use those same
positions. Until machine travel limits are supplied, this is not a calibrated
full-travel scale; the read-only mapping extrapolates below the reference pair.

Call Tool now sequences the local animations: first move the Z graphic to Tool
Change, then rotate the carousel when that animation completes. Tool selection,
Call Tool, and the manual Z buttons are locked throughout. A replacement indexed-
position update cancels the pending animation chain. Verified from Home, below
Home, and already at Tool Change; rotation never begins before the Z prerequisite.
This is presentation-only simulation. Physical sequencing still belongs in the
reviewed HAL/ClassicLadder design with verified position and interlock inputs.
