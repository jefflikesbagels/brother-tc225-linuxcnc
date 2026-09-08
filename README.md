# Brother TC-225 LinuxCNC Retrofit

LinuxCNC configuration, hardware documentation, and operator-interface work
for a Brother TC-225 CNC retrofit.

> [!CAUTION]
> This repository controls real industrial machinery. Treat every HAL, INI,
> ClassicLadder, and QtVCP change as potentially safety-relevant. Review and
> test changes with machine power and output circuits placed in an appropriate
> safe state. Software must not replace the physical E-stop chain, safety
> relays, guards, limits, or other required external interlocks.

## Project status

This is an active retrofit and is **not documented as production-ready**.

Currently present:

- Three-axis XYZ step/direction configuration
- Home and limit input assignments
- Basic external E-stop input path
- Mesa 7I76EU firmware and expansion documentation
- Preliminary 7I85 encoder and Smart Serial configuration
- Terminal-level Mesa pinout tables
- Portrait QtVCP operator screen with live HAL/status integration
- Machine-centered OpenGL toolpath view using configured soft limits
- Three-column macro-variable editor for local, non-persistent, and persistent ranges
- Seven-column tool table with tool/pocket assignments, geometry, and wear offsets
- Physical Servo Enable/MCC sequence with delayed servo enable and MCC feedback gating
- Production ATC M6 remap, realtime guards, and generated ClassicLadder carousel sequence

Still requiring design, wiring verification, and controlled testing:

- Physical encoder scale, direction, index, and closed-loop integration
- Spindle command, feedback, at-speed verification, and orientation
- Tool-changer physical commissioning, recovery procedures, and controlled testing
- Complete E-stop, machine-enable, and drive-ready interlock documentation
- Lubrication monitoring and sequencing
- HMI and MPG control mapping
- FANUC robot interface
- Final QtVCP operator controls and diagnostics

## Hardware architecture

The currently documented Mesa topology is:

```text
LinuxCNC host
└── Ethernet: Mesa 7I76EU (192.168.1.121)
    ├── Stepgen 0: X axis
    ├── Stepgen 1: Y axis
    ├── Stepgen 2: Z axis
    ├── On-card isolated field I/O
    └── P1 expansion: Mesa 7I85
        ├── Encoder 0: X axis
        ├── Encoder 1: Y axis
        ├── Encoder 2: Z axis
        ├── Encoder 3: spindle
        ├── Serial 2 / HostMot2 channel 4: 7I84U, planned FANUC I/O
        ├── Serial 3 / HostMot2 channel 5: 7I84, HMI digital I/O
        └── Serial 4 / HostMot2 channel 6: 7I73, HMI MPG pendant
```

The remote Smart Serial boards have not yet been verified live in this
configuration. The 7I84U was previously reported as not physically connected.

## Main configuration files

| File | Purpose |
|---|---|
| [`Brother_TC225.ini`](Brother_TC225.ini) | Primary LinuxCNC machine configuration |
| [`Brother_TC225.hal`](Brother_TC225.hal) | Realtime components, Mesa setup, motion paths, and core signals |
| [`custom_postgui.hal`](custom_postgui.hal) | HAL additions loaded after QtVCP |
| [`shutdown.hal`](shutdown.hal) | Shutdown-time HAL commands |
| [`custom.clp`](custom.clp) | ClassicLadder project |
| [`tool.tbl`](tool.tbl) | LinuxCNC tool table |
| [`linuxcnc.var`](linuxcnc.var) | Persistent interpreter parameters |

Startup HAL order is:

1. `Brother_TC225.hal`
2. QtVCP screen startup
3. `custom_postgui.hal`

`shutdown.hal` runs during shutdown.

## I/O documentation

The I/O documentation is under [`docs/io`](docs/io/README.md).

The current machine wiring source is [`tc225-signals.csv`](docs/io/tc225-signals.csv).
It is a human-readable assignment list used to generate the HAL signal map.
The board manuals under [`docs/mesa`](docs/mesa/) remain the manufacturer
references; generated intermediate pinout tables are no longer kept in this
repository.

Mesa manuals used as local references are stored in [`docs/mesa`](docs/mesa/).

## Operator interface

The active display is the custom QtVCP screen `brother_tc225`:

- [`brother_tc225.ui`](qtvcp/screens/brother_tc225/brother_tc225.ui)
- [`brother_tc225_handler.py`](qtvcp/screens/brother_tc225/brother_tc225_handler.py)
- [`brother_tc225_dark.qss`](brother_tc225_dark.qss)

The portrait screen includes Run, Edit, MDI, Macros, Tools, ATC and
Diagnostics, with an embedded touch keyboard on Edit, MDI, Macros, and Tools.
Auto, Jog, and MDI physical buttons change LinuxCNC mode without navigating
away from the selected page. The Macros page shows and edits #1–#30,
#100–#199, and #500–#999 in a filtered three-column matrix. The Tools page
uses geometry and wear companion records in the 10,000+ range, with fixed
decimal formatting for inch and metric display. Programs apply the companion
record explicitly with `G43.2 H10000+tool` after `M6`; see
[`docs/tool-wear-offsets.md`](docs/tool-wear-offsets.md) and the [screen documentation](qtvcp/screens/brother_tc225/README.md)
for physical HMI mappings and validation. The production ATC implementation,
programming form, and remaining positive-Z commissioning measurements are
documented in [`atc/README.md`](atc/README.md).

The ATC display shows the mapped carousel position, the ATC Area slowdown switch, the
ATC Home tool-change switch, and the Z-Axis Home switch. The OpenGL viewer is
centered from the configured soft limits; the current INI limits are X 0–420
mm, Y 0–300 mm, and Z −250–50 mm. The positive Z limit is provisional pending
measurement of the ATC switch and stopping margin. The red box in the viewer
is LinuxCNC's soft-limit envelope.

## Read-only diagnostics

Examples of useful read-only checks include:

```bash
mesaflash --device 7i76eu --addr 192.168.1.121 --readhmid
mesaflash --device 7i76eu --addr 192.168.1.121 --sserial
halcmd show pin
halcmd show sig
halcmd show param
halcmd show funct
halcmd show thread
```

Do not use `mesaflash` write, program, reset, reload, register-write, or
output-enable operations without a specific reviewed procedure.

## Development workflow

Before changing machine-control configuration:

1. Inspect every related INI, HAL, ClassicLadder, and QtVCP file.
2. Trace the complete affected signal path.
3. Identify the corresponding physical board connector and terminal.
4. Determine whether ClassicLadder participates.
5. Record the current Git status.
6. Make the smallest practical change.
7. Review and validate the diff.
8. Document a safe operator test that does not bypass interlocks.

Do not automatically command motion, start the spindle, operate pneumatics or
coolant, execute MDI/G-code, enable physical outputs, or restart LinuxCNC after
changing control logic.

## Contributing

Keep commits focused and preserve machine-specific history. Wiring discoveries
should update the machine assignment CSV rather than alter the manufacturer
pinout reference. Mark unverified observations clearly, and include the source
manual, drawing, wire label, or measurement where possible.


## GUI support files

The QtVCP screen keeps its shared storage and tool-table parsing modules beside
the handler in [`qtvcp/screens/brother_tc225`](qtvcp/screens/brother_tc225).
There is no separate PyVCP runtime in this configuration.
