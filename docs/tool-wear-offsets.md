# Tool wear offsets

The Brother TC-225 stores geometry and wear values as separate LinuxCNC tool
records. Geometry tool `Tn` is paired with wear tool `T(n+10000)`:

```text
T1     P1  Z0.511  D3.000   ; geometry
T10001 P11 Z0.000  D0.000   ; wear for T1
```

This is a storage convention. LinuxCNC does not automatically combine those
records when `T1 M6` is executed. Programs must apply the offsets explicitly:

```gcode
T1 M6
G49
G43 H1
G43.2 H10001
```

`G43 H1` applies the geometry offset. `G43.2 H10001` adds the wear record. Use
`G49` before selecting another tool so an old additive wear offset is not left
active:

```gcode
G49
T2 M6
G43 H2
G43.2 H10002
```

`G43.2` is the native LinuxCNC additional-tool-length-offset command; no Python
remap is enabled in this configuration. The `H` value selects the tool record
by tool number, not by pocket number. The `P` value on a wear record is retained
for LinuxCNC bookkeeping and does not cause a tool change when used with
`G43.2`.

Before running a program, verify that the requested `T` and `H` records exist,
that the values use the machine's units, and that the active offset is visible
in the Run/Diagnostics status. Test the sequence with machine power disabled or
in simulation before cutting material.
