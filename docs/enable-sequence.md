# Servo and MCC enable sequence

The physical Servo Enable Button has two independent contact blocks:

- one contact resets the external safety controller directly;
- the second contact is monitored by `7i84 input_14` as `servo-enable-button`.

The HAL sequence assumes `estop-ext` is TRUE only when the released/reset
safety chain is healthy, and `mcc-status` is TRUE only after the MCC feedback
contact has closed.

1. With `estop-ext` FALSE, the MCC command, servo command, and button LED are
   all OFF. Button presses cannot latch the request.
2. The first press resets the external safety controller through its dedicated
   contact. Once `estop-ext` becomes TRUE, the button LED blinks at 0.5 Hz (one second ON, one second OFF) while
   waiting for the enable request.
3. The next press latches the request and commands `7i76EU output_00` (MCC).
   The logic waits for `mcc-status`; after confirmed MCC power remains present
   for one second, it commands `7i76EU output_01` (shared servo enable).
4. After the servo-enable output has remained active for another one second,
   the logic commands `7i76EU output_03` (spindle drive enable). This does not
   start the spindle or command a speed.
5. After spindle drive enable remains active for one second, `7i76EU output_02`
   pulses for 0.5 seconds as the servo-drive alarm reset.
6. The logic waits another 0.5 seconds, then checks the active-high X, Y, Z,
   and spindle drive-healthy inputs.
7. The LED stays on continuously once the servo command and MCC feedback are
   both TRUE. If any monitored status is OFF, the enable latch is reset and
   the LED returns to the step-2 safety-ready blink state.
8. Loss of `estop-ext` immediately removes the request. If MCC feedback does
   not appear within one second, or drops after confirmation, all enable
   commands are removed.

The axis step-generator enables are gated by the shared servo-enable command,
and cycle start is gated by confirmed MCC power. The GUI does not participate
in this safety sequence.

There is currently no separate physical “servo enabled” feedback input in the
I/O map. Therefore HAL can detect loss of the commanded servo state and MCC
feedback, but cannot prove that the servo contactor/drive actually accepted the
output. Add a verified drive-enable confirmation input before treating that
condition as closed-loop feedback.

Before commissioning, verify the polarity and fail-safe behavior of
`estop-ext`, `mcc-status`, and all four drive-healthy inputs. Confirm the
safety controller reset wiring and test with motor power
isolated. Do not test this logic by bypassing the safety controller or E-stop
chain.

The enable-chain graphic shows commands/status as ON/OFF and feedback as border
color. MCC uses `mcc-status`; servo and spindle enable borders are neutral because
no dedicated enable feedback is mapped. Alarm Reset is neutral when OFF and green
when ON. Machine Homed combines X/Y/Z homed status and is included in the
read-only Machine Ready summary. This summary does not gate machine control.
