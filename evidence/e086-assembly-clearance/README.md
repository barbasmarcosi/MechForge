# E086 — Complete typed-package clearance under declared deviations

The required `assembly_clearance` gate consumes the selected common-frame
support layout and E085 response. It includes every typed moving solid in
the BOM plus all materialized sleeves and rails. Every remaining body
requires its own axial coordinate and continuous surface-deviation bound
in metres. The fixture declares the source of these bounds. Transforms
and STEP hashes preserve each part's identity.

Grounded bodies use a rotation enclosure around their joint axes. A
connecting rod uses a circle containing the crank attachment orbit and
the furthest point from its attachment. Translating bodies use their
nominal analytical stroke and a swept bounding solid. For each prohibited
pair the continuous nominal distance lower bound is reduced by the
combined surface-deviation bounds. Contact exemption is restricted
to an owning guide body and its rails or an owning spindle and its
sleeves after verifying those interfaces separately.

| Development case | Solids | Prohibited pairs | Smallest loaded distance lower bound | Outcome |
|---|---:|---:|---:|---|
| Slider-crank with spindle and guide | 8 | 24 | 2.950 mm | Verified |
| Inclined yoke with spindle and guide | 7 | 17 | 3.174 mm | Verified |
| Slider-crank with coplanar motor and crank | 8 | 24 | 0 mm | Failed. Initial overlap 709.049 mm³ |
| Slider-crank with increased declared crank deviation | 8 | 24 | 0 mm | Pending. The nominal bounds pass, and the loaded condition lacks sufficient separation evidence |

Each case requires 1 mm between prohibited pairs. The output re-imports the
assembled STEP and preserves each pair's initial overlap, nominal bound
and loaded bound. The two passing results are conditional on the declared
fixture inputs. Geometry for pins, housings, teeth and fasteners is
outside the typed package; those parts require materialization before they
can enter this check. The model does not infer deflections of unsupported
links from the nominal rigid-body solution.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE/mamba"
build/cad/Scripts/python.exe -m mechforge.run execute examples/machine-assembly-clearance-slider.json --out build/e086-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e086-replay
```

[Pairwise results](summary.json) · [Slider](slider.zip) · [Yoke](yoke.zip) ·
[Collision witness](collision.zip) · [Unresolved loaded bound](unresolved.zip)
