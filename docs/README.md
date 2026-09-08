# Documentation index

This folder contains manufacturer manuals, scanned machine documentation, board
pinouts, and the machine's working I/O records. Manufacturer manuals are
reference material; they do not establish the wiring actually present on this
machine. Physical wiring, voltage, polarity, normal state, and interlock
behavior must be verified before a HAL signal is connected to an output.

## Machine reference

`tc225/` contains the Brother TC-215/TC-225 inch instruction manual. The scan
covers installation, operation, tool handling, ATC operation, maintenance,
external CNC I/O, and error recovery. The manual confirms that the TC-225 has
420 mm X travel, 300 mm Y travel, 250 mm Z travel, a 6000 RPM NT30 spindle,
BT30/P30T-2 tooling, a 10-tool random shortest-path magazine, and 3.1 kW
continuous spindle power. It specifies a four-step manual tool replacement
sequence: Z zero return, spindle orientation, Z ATC-zero positioning, magazine
indexing, and final Z descent. The manual also identifies separate Z zero and Z
ATC-area switches and gives external start, stop, reset, emergency-stop, MFIN,
program-select, and BCD external-output interfaces.

The Brother manual is image-only. A searchable OCR transcription is in
`tc225/ocr/tc215-tc225-inch-instruction-manual.txt`, with a marker for every
PDF page. OCR preserves the source page numbering but may misread diagrams,
decimal values, terminal numbers, and model labels. Use the source page image
for any wiring or safety decision.

## Mesa and I/O

`mesa/` contains the manuals for the configured hardware:

- `7i76euman.pdf`: five differential step/direction channels, isolated analog
  spindle output, spindle direction/enable, one spindle encoder, 32 sinking
  inputs, and 16 configurable outputs. Field I/O uses 5–28 V and outputs are
  limited to 500 mA. The manual recommends normally-closed limit wiring so an
  open circuit is detectable.
- `7i85man.pdf`: four encoder interfaces and five RS-422 serial interfaces.
- `7i84man.pdf` and `7i84uman.pdf`: isolated 32-input/16-output Smart Serial
  field I/O cards. The U variant is the planned FANUC interface in the current
  machine notes.
- `7i73man.pdf`: a Smart Serial pendant/control-panel interface. This machine
  uses its no-keypad/no-LCD hardware mode with one MPG encoder and the expanded
  pendant I/O.

`io/tc225-signals.csv` is the human-maintained machine wiring list used by
`io/generate_hal_mapping.py` to produce the HAL signal map. Board manuals are
kept as the authoritative pin references; generated board-pinout CSVs are not
stored in this repository. The 7I84U, 7I84, and 7I73 assignments are recorded
in the machine wiring documentation and require live verification before use.

## Drives and spindle

`servo/` contains two SD-series AC servo-drive manuals. They describe pulse/
direction position control, encoder feedback, servo-enable, alarm reset, pulse
inhibit, alarm and in-position outputs, brake output, parameterized electronic
gear ratios, and alarm codes. The exact drive model, motor, encoder resolution,
and parameter set still need to be read from the installed hardware. The planned
Z-axis holding function will use the Z servo drive's HOLD interface instead of a
dedicated Mesa brake-release output. Its terminal, polarity, parameters, timing,
and behavior on disable, fault, E-stop, and power loss remain to be verified.

`spindle/` contains CTB motor information and a GH AC servo-drive manual. The
GH manual covers 400 V-class drives from 1.5 to 315 kW, analog and pulse control,
encoder options, braking, thermal protection, wiring, and commissioning. It is
not safe to select a parameter set from the family manual without the actual
drive and motor nameplates. The CTB motor sheet documents encoder wiring,
normally-closed thermal protection, and an optional DC 23 V power-off brake.

## Safety

`safety/` contains Pilz PNOZ X6 and PZE X4V safety-relay manuals. The X6 is a
safety-circuit interruption device for functions such as E-stop and guards; the
X4V is an expansion module whose achievable safety level depends on its base
unit and feedback loop. These manuals support designing the hardwired safety
chain; they do not prove how this machine is currently wired.

## Lubrication

`lube/P-107207.pdf` documents the LHL P-102/P-107/P-202/P-207 24 VDC grease
pumps, including 5/8 MPa variants, level-switch and pump-stop outputs, a 10
second minimum interval, and optional manual feed. The two accompanying images
show the pump flowchart and terminal wiring. Their OCR transcriptions are in
`lube/ocr/`; the original diagrams should be used for terminal identification.

## Robot material

`robot/` contains broad FANUC R-J3iB maintenance/controller manuals and one
short Miller welding ArcTool setup guide. The Miller guide is unrelated to CNC
machine control unless the installed robot is actually configured for that
welder. The large FANUC manuals cover many robot models, so the installed robot
model and controller options must be identified before using them for wiring.
The accompanying CRM79 image is a peripheral I/O connector table; its OCR is in
`robot/ocr/`.

## Verification priorities

The documents are sufficient to prepare a wiring and signal inventory, but not
to authorize connections. The next useful records are the actual drive and
motor nameplates, a photographed control-cabinet terminal layout, verified
Mesa Smart Serial discovery output, the Pilz relay part numbers and feedback
loop wiring, and the Brother external-I/O terminal labels. Record each signal's
normal state, active state, voltage, common, load, and fail-safe behavior in
`io/tc225-signals.csv` before enabling it in HAL.
