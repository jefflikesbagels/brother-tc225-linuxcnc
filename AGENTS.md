# Brother TC-225 LinuxCNC Retrofit

This repository contains the live LinuxCNC configuration for a real Brother
TC-225 CNC machine.

## Goals

Assist with:

- LinuxCNC INI configuration
- HAL configuration and troubleshooting
- Mesa hardware and I/O mapping
- ClassicLadder development
- QtVCP UI development
- Python QtVCP handlers
- machine documentation
- diagnostics and troubleshooting

## Machine safety

This repository controls physical industrial machinery.

Never automatically:

- command axis movement
- jog an axis
- home an axis
- start or command the spindle
- operate coolant
- operate pneumatic outputs
- clamp or release a tool
- operate the tool changer
- enable physical Mesa outputs
- bypass E-stop circuitry
- bypass limit switches
- bypass safety interlocks
- execute MDI commands
- run G-code
- use halcmd setp on hardware outputs

Do not automatically restart LinuxCNC after modifying machine-control logic.

Safety-related changes must be shown to the operator for review before testing.

## Diagnostics

Read-only diagnostics are encouraged, including:

- linuxcnc_var
- halcmd show pin
- halcmd show sig
- halcmd show param
- halcmd show funct
- halcmd show thread
- git status
- git diff
- git log
- grep
- rg
- find
- journalctl
- log inspection

Do not use halcmd setp against physical outputs unless explicitly instructed.

## Development workflow

Before changing configuration:

1. Inspect all related files.
2. Trace the complete affected HAL signal path.
3. Determine whether ClassicLadder participates in the signal path.
4. Check git status.
5. Make the smallest practical change.
6. Review git diff.
7. Explain the change.
8. Explain how it can be safely tested.

Do not rewrite large portions of working HAL merely for style.

## Architecture

Prefer:

- INI for machine configuration
- HAL for realtime signal routing
- ClassicLadder for machine sequencing and PLC-style logic
- QtVCP for the operator interface
- QtVCP Python handlers for UI-specific behavior

Do not put safety-critical machine sequencing inside the GUI.

## ClassicLadder

Before changing a ClassicLadder rung:

- identify every input involved
- identify every output involved
- trace those signals into HAL
- determine the corresponding physical Mesa I/O where possible

Tool changer logic requires particularly careful review.

## QtVCP

Use QtVCP for the custom Brother TC-225 operator interface.

Prefer standard QtVCP widgets, ACTION, STATUS and HAL mechanisms over manually
reimplementing LinuxCNC behavior.

Keep machine control logic outside the GUI whenever practical.

## Documentation

Maintain documentation for:

- machine architecture
- Mesa cards
- physical I/O
- HAL signals
- ClassicLadder I/O
- E-stop chain
- axis configuration
- spindle configuration
- tool changer
- lubrication
- operator controls
- QtVCP architecture
