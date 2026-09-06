# Brother TC-225 I/O documentation

The `board-pinouts/` CSV files are manufacturer-reference tables transcribed
from the Mesa manuals in `docs/mesa/`. Each user-wiring terminal is one row.
The `manual_page` column refers to the printed manual page number. The 7I73
table reflects this machine's no-keypad/no-LCD hardware mode with one MPG
encoder; its P1 keypad/LCD pins are documented as expanded pendant I/O.

Machine-specific assignments are maintained in the INI, HAL, and ClassicLadder
configuration. Do not change a board pin identity to describe a machine wire;
keep physical wiring notes alongside the relevant configuration documentation.

HAL names for disconnected Smart Serial boards are explicitly marked as
expected templates. Confirm them with `halcmd show pin` after connection.
`verified=false` means the entry has not been physically checked at the machine.

These tables do not authorize energizing outputs. Verify voltage, commons,
load current, suppression, and external interlocks before connecting any HAL
signal to a physical output.
