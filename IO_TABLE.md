# Brother TC-225 I/O and Wiring Worksheet

Use this worksheet to record the physical wiring before creating or changing
HAL logic. Enter `Unknown`, `Not connected`, or `Not applicable` where needed;
do not guess.

## Documentation conventions

- Record connector and terminal markings exactly as printed on the hardware.
- For an input, state the measured electrical level in both normal and active
  conditions.
- For an output, identify the actual connected load and its rated current.
- Record whether contacts are normally open (NO) or normally closed (NC).
- Record whether encoder signals are differential or single-ended.
- Do not energize an output merely to complete this worksheet.

## Controller hardware

| Item | Manufacturer/model | Hardware revision | Firmware/bitfile | Address or channel | Power source | Notes |
|---|---|---|---|---|---|---|
| Main controller | Mesa 7I76EU | Unknown | Unknown | 192.168.1.121 | Unknown | |
| Encoder/serial expansion | Mesa 7I85 | Unknown | Unknown | 7I76EU expansion port P1 | From 7I76EU / Unknown | X/Y/Z encoders use encoder channels 0-2 |
| HMI digital I/O | Mesa 7I84 | Unknown | Unknown | 7I85 serial connector 3 / host channel 5 | Local field power / Unknown | Connected; front HMI panel |
| HMI MPG pendant | Mesa 7I73 | Unknown | Unknown | 7I85 serial connector 4 / host channel 6 | Smart Serial cable / Unknown | Connected; front HMI MPG pendant |
| Robot digital I/O | Mesa 7I84U | Unknown | Unknown | 7I85 serial connector 2 / host channel 4 | Unknown | Planned FANUC robot interface |
| Other device | | | | | | |

## Smart Serial connection

| Item | Value | Notes |
|---|---|---|
| 7I76EU expansion connector | P1 | 7I85 is plugged into this connector |
| FPGA firmware/bitfile for P1 | Unknown | Must support the required 7I85 encoder and serial interfaces |
| 7I85 serial channel used by 7I84 | Serial connector 3 / host channel 5 | Front HMI digital I/O |
| 7I85 serial channel used by 7I73 | Serial connector 4 / host channel 6 | Front HMI MPG pendant |
| 7I85 serial channel used by 7I84U | Serial connector 2 / host channel 4 | FANUC robot interface |
| Cable types and lengths | Unknown | Record separately for each remote board |
| 7I84 address/jumper settings | Unknown | Front HMI digital I/O |
| 7I73 address/jumper settings | Unknown | Front HMI MPG pendant |
| 7I84U address/jumper settings | Unknown | Planned robot interface |
| Remote-board power arrangement | Unknown | Record supply, common, isolation, and protection for each board |

## Axis drives and mechanics

| Axis | Drive manufacturer/model | Command type | Motor model/type | Motor rev per screw rev | Screw travel per rev | Maximum motor RPM | Drive-enable requirement | Drive-ready/fault signals | Notes |
|---|---|---|---|---:|---:|---:|---|---|---|
| X | | Step/dir / Analog / Other | | | | | | | |
| Y | | Step/dir / Analog / Other | | | | | | | |
| Z | | Step/dir / Analog / Other | | | | | | | |

## Axis command wiring

| Axis | Board | Connector/terminal | Channel | Signal | Electrical type | Destination drive terminal | Wire label | Shield termination | Notes |
|---|---|---|---:|---|---|---|---|---|---|
| X | 7I76EU | | Stepgen 00 | STEP+ | | | | | |
| X | 7I76EU | | Stepgen 00 | STEP- | | | | | |
| X | 7I76EU | | Stepgen 00 | DIR+ | | | | | |
| X | 7I76EU | | Stepgen 00 | DIR- | | | | | |
| Y | 7I76EU | | Stepgen 01 | STEP+ | | | | | |
| Y | 7I76EU | | Stepgen 01 | STEP- | | | | | |
| Y | 7I76EU | | Stepgen 01 | DIR+ | | | | | |
| Y | 7I76EU | | Stepgen 01 | DIR- | | | | | |
| Z | 7I76EU | | Stepgen 02 | STEP+ | | | | | |
| Z | 7I76EU | | Stepgen 02 | STEP- | | | | | |
| Z | 7I76EU | | Stepgen 02 | DIR+ | | | | | |
| Z | 7I76EU | | Stepgen 02 | DIR- | | | | | |

## Encoder specifications

| Axis/function | Encoder manufacturer/model | Board/channel | Supply voltage | Signal format | Lines or pulses/rev | Quadrature counts/rev | Index present | Maximum RPM | Calculated maximum count frequency | Mounted on | Notes |
|---|---|---|---:|---|---:|---:|---|---:|---:|---|---|
| X | | 7I85 encoder 0 | | Differential / Single-ended | | | Yes / No | | | Motor / Screw / Scale | |
| Y | | 7I85 encoder 1 | | Differential / Single-ended | | | Yes / No | | | Motor / Screw / Scale | |
| Z | | 7I85 encoder 2 | | Differential / Single-ended | | | Yes / No | | | Motor / Screw / Scale | |
| Spindle | | 7I85 encoder 3 | | Differential / Single-ended | | | Yes / No | | | Motor / Spindle | |

## Encoder wiring

| Axis/function | Board/channel | Connector/terminal | Signal | Encoder wire/color | Voltage measured | Shield/drain termination | Notes |
|---|---|---|---|---|---:|---|---|
| X | | | A+ | | | | |
| X | | | A- | | | | |
| X | | | B+ | | | | |
| X | | | B- | | | | |
| X | | | Z+/Index+ | | | | |
| X | | | Z-/Index- | | | | |
| X | | | Encoder power | | | | |
| X | | | Encoder common | | | | |
| Y | | | A+ | | | | |
| Y | | | A- | | | | |
| Y | | | B+ | | | | |
| Y | | | B- | | | | |
| Y | | | Z+/Index+ | | | | |
| Y | | | Z-/Index- | | | | |
| Y | | | Encoder power | | | | |
| Y | | | Encoder common | | | | |
| Z | | | A+ | | | | |
| Z | | | A- | | | | |
| Z | | | B+ | | | | |
| Z | | | B- | | | | |
| Z | | | Z+/Index+ | | | | |
| Z | | | Z-/Index- | | | | |
| Z | | | Encoder power | | | | |
| Z | | | Encoder common | | | | |

## General digital inputs

Add rows as needed. Preserve the physical input number even if an input is
unused.

| Board | Connector/terminal | Physical channel | Proposed HAL signal | Machine function | Source device | Contact/signal type | Normal voltage/state | Active voltage/state | Fail-safe state | Wire label | Verified | Notes |
|---|---|---:|---|---|---|---|---|---|---|---|---|---|
| 7I76EU | | Input 00 | | | | NO / NC / Electronic | | | | | No | Currently configured as X positive limit |
| 7I76EU | | Input 01 | | | | NO / NC / Electronic | | | | | No | Currently configured as X negative limit |
| 7I76EU | | Input 02 | | | | NO / NC / Electronic | | | | | No | Currently configured as X home |
| 7I76EU | | Input 03 | | | | NO / NC / Electronic | | | | | No | Currently configured as Y positive limit |
| 7I76EU | | Input 04 | | | | NO / NC / Electronic | | | | | No | Currently configured as Y negative limit |
| 7I76EU | | Input 05 | | | | NO / NC / Electronic | | | | | No | Currently configured as Y home |
| 7I76EU | | Input 06 | | | | NO / NC / Electronic | | | | | No | Currently configured as Z positive limit |
| 7I76EU | | Input 07 | | | | NO / NC / Electronic | | | | | No | Currently configured as Z negative limit |
| 7I76EU | | Input 08 | | | | NO / NC / Electronic | | | | | No | Currently configured as Z home |
| 7I76EU | | Input 09 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 10 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 11 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 12 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 13 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 14 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 15 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 16 | | | | NO / NC / Electronic | | | | | No | Currently configured as external E-stop |
| 7I76EU | | Input 17 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 18 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 19 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 20 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 21 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 22 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 23 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 24 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 25 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 26 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 27 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 28 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 29 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 30 | | | | NO / NC / Electronic | | | | | No | |
| 7I76EU | | Input 31 | | | | NO / NC / Electronic | | | | | No | |
| 7I84 (HMI) | | Input 00 | | | | NO / NC / Electronic | | | | | No | Add rows through input 31 as wiring is inventoried |
| 7I73 (pendant) | | Input 00 | | | | NO / NC / Electronic | | | | | No | Availability depends on keypad and I/O configuration |
| 7I84U (robot) | | Input 00 | | | | NO / NC / Electronic | | | | | No | Planned/not connected; add rows as interface is designed |

## General digital outputs

Do not test or energize outputs merely to identify them.

| Board | Connector/terminal | Physical channel | Proposed HAL signal | Machine function | Connected load/device | Field voltage | Rated/load current | Output drives load directly or via relay | De-energized machine state | Required interlocks | Suppression fitted | Wire label | Verified | Notes |
|---|---|---:|---|---|---|---:|---:|---|---|---|---|---|---|---|
| 7I76EU | | Output 00 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | Currently configured as machine enabled |
| 7I76EU | | Output 01 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | Currently configured from Z enable |
| 7I76EU | | Output 02 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | |
| 7I76EU | | Output 03 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | |
| 7I76EU | | Output 04 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | |
| 7I76EU | | Output 05 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | |
| 7I76EU | | Output 06 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | |
| 7I76EU | | Output 07 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | |
| 7I76EU | | Output 08 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | |
| 7I76EU | | Output 09 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | |
| 7I76EU | | Output 10 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | |
| 7I76EU | | Output 11 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | |
| 7I76EU | | Output 12 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | |
| 7I76EU | | Output 13 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | |
| 7I76EU | | Output 14 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | |
| 7I76EU | | Output 15 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | |
| 7I84 (HMI) | | Output 00 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | Add rows through output 15 as wiring is inventoried |
| 7I73 (pendant) | | Output 00 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | Availability depends on keypad and I/O configuration |
| 7I84U (robot) | | Output 00 | | | | | | Direct / Relay | | | Yes / No / Unknown | | No | Planned/not connected; add rows as interface is designed |

## Safety and machine-enable chain

| Function | Source device/contact | Board terminal/input | Normal state | Tripped state | External safety hardware involved | HAL should monitor, control, or both | Reset method | Verified | Notes |
|---|---|---|---|---|---|---|---|---|---|
| Main E-stop loop | | | | | | Monitor only / Unknown | | No | |
| Safety relay healthy | | | | | | Monitor only / Unknown | | No | |
| Machine contactor feedback | | | | | | Monitor only / Unknown | | No | |
| Drive enable permission | | | | | | | | No | |
| X drive ready | | | | | | | | No | |
| X drive fault | | | | | | | | No | |
| Y drive ready | | | | | | | | No | |
| Y drive fault | | | | | | | | No | |
| Z drive ready | | | | | | | | No | |
| Z drive fault | | | | | | | | No | |
| Guard/door interlock | | | | | | | | No | |
| Air pressure OK | | | | | | | | No | |

## Limits and home switches

| Axis | Function | Switch/sensor model | Board terminal/input | NO/NC/electronic | Normal voltage/state | Active voltage/state | Shared or dedicated | Physical location | Verified | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| X | Negative limit | | | | | | | | No | |
| X | Home | | | | | | | | No | |
| X | Positive limit | | | | | | | | No | |
| Y | Negative limit | | | | | | | | No | |
| Y | Home | | | | | | | | No | |
| Y | Positive limit | | | | | | | | No | |
| Z | Negative limit | | | | | | | | No | |
| Z | Home | | | | | | | | No | |
| Z | Positive limit | | | | | | | | No | |

## Spindle

| Function | Source/destination device | Device terminal | Mesa board terminal/channel | Electrical type/range | Normal state | Active state | Wire label | Verified | Notes |
|---|---|---|---|---|---|---|---|---|---|
| Spindle speed command | | | | 0-10 V / PWM / Serial / Other | | | | No | |
| Spindle enable | | | | | | | | No | |
| Spindle clockwise | | | | | | | | No | |
| Spindle counterclockwise | | | | | | | | No | |
| Spindle brake | | | | | | | | No | |
| Spindle drive ready | | | | | | | | No | |
| Spindle drive fault | | | | | | | | No | |
| Spindle at speed | | | | | | | | No | |
| Spindle encoder A | | | | | | | | No | |
| Spindle encoder B | | | | | | | | No | |
| Spindle encoder index | | | | | | | | No | |
| Orient command | | | | | | | | No | |
| Orient angle command | | | | | | | | No | |
| Orientation complete | | | | | | | | No | |
| Orientation fault | | | | | | | | No | |

## Tool changer inputs

| Sequence function | Sensor/device | Board terminal/input | Normal state | Active state | Mechanical meaning | Required for safe motion/output | Wire label | Verified | Notes |
|---|---|---|---|---|---|---|---|---|---|
| Tool clamped | | | | | | | | No | |
| Tool unclamped | | | | | | | | No | |
| Carousel/pot home | | | | | | | | No | |
| Carousel/pot position | | | | | | | | No | |
| Arm home/retracted | | | | | | | | No | |
| Arm extended | | | | | | | | No | |
| Arm rotated | | | | | | | | No | |
| Pot up | | | | | | | | No | |
| Pot down | | | | | | | | No | |
| Tool present in spindle | | | | | | | | No | |
| Tool present in pot | | | | | | | | No | |
| Air pressure OK | | | | | | | | No | |

## Tool changer outputs

| Sequence function | Actuator/device | Board terminal/output | Load voltage/current | De-energized mechanical state | Required permissives | Opposing output/interlock | Wire label | Verified | Notes |
|---|---|---|---|---|---|---|---|---|---|
| Tool clamp/unclamp | | | | | | | | No | |
| Carousel/pot forward | | | | | | | | No | |
| Carousel/pot reverse | | | | | | | | No | |
| Arm extend | | | | | | | | No | |
| Arm retract | | | | | | | | No | |
| Arm rotate forward | | | | | | | | No | |
| Arm rotate reverse | | | | | | | | No | |
| Pot up | | | | | | | | No | |
| Pot down | | | | | | | | No | |
| Tool-change air blast | | | | | | | | No | |

## Lubrication

| Function | Sensor/actuator model | Board terminal/channel | Input or output | Electrical type | Normal state | Active state | Timing/cycle requirement | Alarm consequence | Wire label | Verified | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Lube pump command | | | Output | | | | | | | No | |
| Lube pressure/cycle confirmation | | | Input | | | | | | | No | |
| Low lubricant level | | | Input | | | | | | | No | |
| Pump overload/fault | | | Input | | | | | | | No | |

## Coolant and auxiliary equipment

| Function | Device/load | Board terminal/channel | Input or output | Voltage/current | Normal state | Active state | Required interlocks | Wire label | Verified | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| Flood coolant | | | Output | | | | | | No | |
| Mist coolant | | | Output | | | | | | No | |
| Washdown | | | Output | | | | | | No | |
| Work light | | | Output | | | | | | No | |
| Chip removal | | | Output | | | | | | No | |

## Operator panel and 7I73 I/O

| Control/indicator | Device type | 7I73 connector/pin or channel | Input/output/analog/encoder/keypad | Electrical behavior | Normal state | Active state or range | Proposed HAL signal | Wire label | Verified | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| E-stop status indicator | | | | | | | | | No | Do not route the safety function through GUI logic |
| Cycle start | Pushbutton | | Input | | | | | | No | |
| Feed hold | Pushbutton | | Input | | | | | | No | |
| Reset | Pushbutton | | Input | | | | | | No | |
| Axis selector | Selector | | Input/keypad | | | | | | No | |
| Jog increment selector | Selector | | Input/keypad | | | | | | No | |
| MPG | Encoder | | Encoder | | | | | | No | |
| Feed override | Potentiometer/encoder | | Analog/encoder | | | | | | No | |
| Rapid override | Potentiometer/encoder | | Analog/encoder | | | | | | No | |
| Spindle override | Potentiometer/encoder | | Analog/encoder | | | | | | No | |
| Machine-on lamp | Lamp/LED | | Output | | | | | | No | |
| Alarm lamp | Lamp/LED | | Output | | | | | | No | |

## Power supplies and commons

| Supply/function | Nominal voltage | Measured voltage | Source/protection | Positive distribution | Common/return distribution | Bonded to chassis? | Devices powered | Notes |
|---|---:|---:|---|---|---|---|---|---|
| 7I76EU logic | | | | | | | | |
| 7I76EU field I/O | | | | | | | | |
| 7I85 | | | | | | | Encoder interface and Smart Serial expansion | |
| 7I84 HMI | | | | | | | Front-panel digital I/O | |
| 7I73 pendant | | | | | | | HMI MPG pendant | |
| 7I84U robot | | | | | | | Planned; not currently connected | |
| Encoder supply | | | | | | | | |
| Input sensor supply | | | | | | | | |
| Output/load supply | | | | | | | | |

## Open questions and verification log

| Date | Item/question | Observation or measurement | Method | Machine power state | Verified by | Follow-up required |
|---|---|---|---|---|---|---|
| | | | | | | |
