"""E031 probe 3: the E022 sphere probe found the contact; probe 2 did not. What differs?

Every variant is the same physical motion: a 1 mm sphere on a 5 mm orbit about the z axis through
(X, 0), turning a quarter turn, passing a fixed 1 mm sphere at 60 degrees on that orbit.
Variants change only how the scene is written: where the fixed sphere's vertices sit versus its
transform, and where the moving sphere's rotation axis sits (X).
Run: python -I evidence/e031-fcl-ccd/probe3.py > evidence/e031-fcl-ccd/probe3.out.json
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
s_ = importlib.util.spec_from_file_location('probe', ROOT / 'evidence/e031-fcl-ccd/probe_lib.py')
P = importlib.util.module_from_spec(s_); s_.loader.exec_module(P)
import cadquery as cq  # noqa: E402

exact = math.pi / 3 - 2 * math.asin(0.2)
moving, _ = P.mesh(cq.Workplane().sphere(1.).translate((5., 0., 0.)).val().wrapped)
rows = []
for X in (0., 10.):
    fx, fy = X + 2.5, 5 * math.sin(math.pi / 3)
    at_origin, _ = P.mesh(cq.Workplane().sphere(1.).val().wrapped)
    in_place, _ = P.mesh(cq.Workplane().sphere(1.).translate((fx, fy, 0.)).val().wrapped)
    variants = {'fixed_vertices_in_place_identity_transform': (in_place, P.T(0.)),
                'fixed_vertices_at_origin_translated_transform': (at_origin, P.T(0., fx, fy))}
    for name, (fixed, tf) in variants.items():
        for motion in ('CCDM_SCREW', 'CCDM_LINEAR'):
            h, toc = P.ccd(moving, P.T(0., X), P.T(math.pi / 2, X), fixed, tf, tf, motion)
            rows.append({'axis_x_mm': X, 'fixed_sphere': name, 'motion': motion, 'collide': h,
                         'contact_angle_rad': toc * math.pi / 2 if h else None, 'exact_rad': exact})
json.dump({'python-fcl': P.W._version('python-fcl'), 'rows': rows}, sys.stdout, indent=1)
