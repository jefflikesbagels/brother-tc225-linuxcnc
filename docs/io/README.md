# Brother TC-225 I/O documentation

The `board-pinouts/` CSV files are manufacturer-reference tables transcribed
from the Mesa manuals in `docs/mesa/`. Each user-wiring terminal is one row.
The `manual_page` column refers to the printed manual page number.

The `machine/` files record this machine's assignments. Do not change a board
pin identity to describe machine wiring; add that wiring to
`machine/terminal-assignments.csv`.

HAL names for disconnected Smart Serial boards are explicitly marked as
expected templates. Confirm them with `halcmd show pin` after connection.
`verified=false` means the entry has not been physically checked at the machine.

These tables do not authorize energizing outputs. Verify voltage, commons,
load current, suppression, and external interlocks before connecting any HAL
signal to a physical output.
