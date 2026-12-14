# E067 — Continuous rotary and linear outputs in one typed graph

An internal development requirement asks for −120 rpm at a rotary port, 60 strokes per minute
at a slider and simultaneous signed loads. Nine topologies are evaluated, one passes both the
graph solver and the independent closed-form checks. The winner uses a −2 stage for the rotary
port and direct drive for the slider. It produces 40 mm stroke and 0.13117 N·m peak input torque.
The separate regression also puts two rotary outputs on one shaft and exercises summed torques.

```powershell
build/cad/Scripts/python.exe -m mechforge.synthesis examples/synthesis-mixed-rotary.json build/mixed-rotary-replay
```

The [request](request.json) and [raw report](result.json) preserve the declared search and rejections.
