# Windows and WSL2 replay, 2026-12-13

This is a cross-platform development replay. See
[development state](../../docs/DEVELOPMENT_STATE.md) for the host, profiles,
commands and limitations. No E026 benchmark ran.

The initial seven four-bar and IR tests passed. The restricted shell denied access
to newly created temporary directories. On the host, core discovery at bcd2f58
ran 119 tests in 25.785 s with four CadQuery import errors and 29 skips.
The first combined run had 17 errors originating in OCP.IVtkOCC and seven
skips. The cause of that transient import failure was not established.
The completed profiles passed 129 tests including five skips before E047
tests were added. The [later discovery log](regression-final.txt) at c8f9995
records 128 passes and five skips in 276.709 s. The three PyChrono tests,
one ROSS test and one CalculiX test all passed separately in Ubuntu.
See chrono-wsl.log, ross-wsl.log and fem-final.log. chrono-final.log includes
a repeat after hardening reaction comparisons. Later E052 changes had a
focused 19-test run with CAD enabled, all passed in 17.073 s.

## E045

With the initial core environment and unmodified algorithm, 54 evaluated and
solved, two feasible and independently checked, zero verification failures.
The same winner and zero maximum absolute difference in peak torque over
54 rows versus the archive. Local raw run under build/e045. Original
Windows source and output hashes can differ because the checkout used CRLF.
[E050](../e050-prefilter/) is the separate optional prefilter replay.

## E019 and E037

Using the original request files and the original numerical gates, replayed
both FEM tasks under Ubuntu with the MechForge solver revisions at 6173014
or earlier in this series (the FEM solver and workers are unchanged from
bcd2f58). All 30 and five checks passed respectively. The two JSON reports
contain fresh manifests, check values, differences from archived metrics and
hash discrepancies. Local full artifacts were kept under build/ to avoid
committing duplicate meshes. Both fresh runs passed byte verification.

- E019 has 106 of 142 artifact hashes identical. Of 30 deliberately untracked
  files, all 20 meshes and input decks matched and ten FRD files differed.
  Largest absolute change in a relative check was 1.47e-15 or less.
- E037 has 22 of 30 identical hashes. Largest absolute change in a relative
  check was 5.73e-16 or less.

The original E019 manifest remains incomplete. Never substitute the new
results for missing historical bytes. Reproduce with fresh output directories.

```sh
for name in e019-gmsh-calculix e037-shaft-fem
do
  python -m mechforge.run execute evidence/$name/run/request.json --out build/$name
  python -m mechforge.run verify build/$name
done
```
