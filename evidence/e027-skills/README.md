# E027 — External skill repositories: identity, license, audit and cross-checks

Each repository was shallow-cloned read-only at the commit below and read before anything ran.
No collection was installed (no `npx skills add --all`, no installer scripts). Only two scripts
ran, both copied into an empty directory and run with `python -I` after reading their source
(stdlib and numpy only, no network, no subprocess, no file writes outside that directory).

| repository | commit (pinned) | license | decision |
|---|---|---|---|
| BaratiLab/mechanical-engineering-skills | 119b1a946e2ea43784f5d045057b59757a1a7dd1 (2026-11-03) | MIT | two scripts used as outside reference checks; the other 31 skills not adopted |
| (LinkD) | the `linkage-synthesis` skill of the repository above | MIT | kinematics checked; the trained LinkD model is not public (the skill says so), so the diffusion sampler is BLOCKED |
| earthtojake/text-to-cad | 644b13f8a41a7acc72084fa234176a861577904b (2026-12-11) | MIT | REJECTED for now |
| Valpatel/cad-agent | 8fb585297a4dcd4678fa4f847a940a2042b3027f (2026-12-12) | MIT | REJECTED |
| el4cteo/blender-skills | ab56338e2c785a959d99fbaf31424e3dbae301fd (2026-12-12) | MIT | FEASIBILITY_CHECKED, not installed |
| ahnobari/LInK | caff27e92fd3fda8e5176ea07af8e880d6e53304 (2024-10-14) | CC BY-NC-SA 4.0 | REJECTED |

## Cross-checks that ran

`me_sizing_crosscheck.py` → `me_sizing_crosscheck.out.json` (machine-element-sizing, `me_sizing.py`,
SHA-256 in the output). Inputs from the E014 stage winner, crossing the boundary in the skill's
units (N, mm, N·mm, MPa) through Pint:
- Required ball-bearing dynamic rating C for all four supports (ISO 281, L10 10 000 h, 90 %
  reliability): identical to the native E013 value (relative difference 0.0).
- Von Mises stress at the skill's DE-Goodman diameter: the skill prints its yield safety factor
  rounded to 3 decimals (3.438 and 3.749); the native screen gives 3.43837 and 3.74877 at the same
  diameters, within the rounding half-width 5e-4. A strict 1e-9 comparison of the stress
  derived from the printed factor fails (1.1e-4) only because of that rounding; the first version of
  the script used the strict comparison and the rounding-aware one replaced it after reading
  `check()` in the skill.
- Informational, not a native capability: DE-Goodman fatigue diameters 4.27 mm (driver) and
  4.07 mm (driven) with AISI 1045 cold-drawn from the skill's own `references/materials.md`,
  Kf = Kfs = 1 (no notch, optimistic), reliability 0.99, safety factor 1.5. The native 5 mm bore is
  above both, but with no notch factor and no measured material data this is not a fatigue verdict.

`linkage_crosscheck.py` → `linkage_crosscheck.out.json` (linkage-synthesis, `linkage.py`, the LinkD
representation and kinematics). The MechForge four-bar converted to the LinkD node format: the
skill validates it (link-length drift 4.9e-17 m) and its 200-angle path of the coupler–rocker joint
matches the native planar solver to 1.8e-16 m (limit 1e-9 m).

## Why the others are not adopted

- text-to-cad: installs with `curl … | sh` from a website, ships an MCP server and a web UI with an
  analytics-consent component, and includes a skill for a paid ordering service (SendCutSend).
  Its CAD core overlaps with the CadQuery and build123d stack already here. Revisit only with the
  owner's decision on the installer and the services.
- cad-agent: about 2 700 Python files; its evaluation tools need paid model API keys
  (Anthropic, OpenAI) and its parts skill downloads from McMaster-Carr with a browser. Paid APIs are
  out of scope without authorization.
- blender-skills: no installer or network calls found in the scan, but it needs Blender (`bpy`
  5.3.1 wheel is 408 MB) and covers rendering, texturing and animation, not engineering checks.
  Kept as an option for the visual profile.
- LInK: non-commercial license (CC BY-NC-SA 4.0), needs PyTorch with CUDA 12.1, and its
  `Download.py` fetches checkpoints. Not compatible with an unrestricted engineering tool.

The pattern scan (counts of files mentioning `curl | sh`, `pip install`, subprocess, HTTP calls,
telemetry and API keys) is a first filter, not a security review; nothing from these four
repositories ran.
