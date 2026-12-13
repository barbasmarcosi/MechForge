# E053 — axial packaging of the E028 stage, 2026-12-13

Use the original E028 run2 stage, gear and separate bearing runs, nominal
gear spacing and first mesh pose. Compare the two layouts in
examples/axial-stage.json. All offsets are measured from the gear midplane
to the midpoint of the pair of bearing centres. Keep the original spans.
The coplanar bearings should intersect, the staggered pairs should have
1 mm axial separation. Require all pairwise component common volumes at
most 1e-6 mm³, including nominal line-to-line fits. Re-evaluate both shaft
screens at the new load positions with original limits. Require valid
reimported solids, identical count, total volume within 1e-6 relative and
individual solid centroids within 1e-5 mm after STEP exchange. Preserve
negative results. Assumed shaft density, extension and offsets are development
inputs. One static pose. No linkage, retention, housing or load-transfer
features. Nominal fits transmit no modeled torque.
