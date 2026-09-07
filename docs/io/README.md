# Brother TC-225 I/O documentation

`tc225-signals.csv` is the human-readable machine wiring list. It is the
source used by `generate_hal_mapping.py` to enumerate the reviewed HAL nets.
Manufacturer pin references remain in the Mesa manuals under `docs/mesa/`.

Machine-specific assignments are maintained in the CSV, INI, HAL, and
ClassicLadder configuration. Do not change a board pin identity to describe a
machine wire without recording the physical assignment in the CSV.

HAL names for disconnected Smart Serial boards are explicitly marked as
expected templates. Confirm them with `halcmd show pin` after connection.
`verified=false` means the entry has not been physically checked at the machine.

These tables do not authorize energizing outputs. Verify voltage, commons,
load current, suppression, and external interlocks before connecting any HAL
signal to a physical output.
