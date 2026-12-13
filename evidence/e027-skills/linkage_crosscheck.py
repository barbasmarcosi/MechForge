"""Cross-check the LinkD kinematics of BaratiLab linkage-synthesis (linkage.py, pinned) against the
native planar solver on the MechForge four-bar over a full crank turn (200 angles).

Usage (repo root, core interpreter): PYTHONPATH=. python evidence/e027-skills/linkage_crosscheck.py SKILL_REPO > linkage_crosscheck.out.json
linkage.py (numpy only; read before running) is copied to a fresh directory and run with `python -I`.
"""
import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from mechforge.planar import Mechanism
from mechforge.planar_examples import fourbar

PIN = '119b1a946e2ea43784f5d045057b59757a1a7dd1'
LIMIT_M = 1e-9


def main(repo):
    repo = Path(repo)
    head = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    if head != PIN:
        raise SystemExit('skill repo is not at the pinned commit ' + PIN)
    src = repo / 'skills/linkage-synthesis/scripts/linkage.py'
    spec = fourbar(); m = Mechanism(spec); q0 = m.initial.copy()
    pt = lambda q, body, anchor: m.point(body, np.array(anchor, float), q, np.zeros(m.n))[0]
    jr = spec['joints']
    nodes = [[0., 0.], pt(q0, 'crank', jr[1]['anchor_a_m']).tolist(), [jr[3]['anchor_a_m'][0], 0.], pt(q0, 'rocker', jr[2]['anchor_b_m']).tolist()]
    mech = {'nodes': nodes, 'fixed': [0, 2], 'edges': [[0, 1], [1, 3], [2, 3]], 'motor': [0, 1], 'effector': 3}
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copy(src, Path(tmp) / 'linkage.py'); (Path(tmp) / 'mech.json').write_text(json.dumps(mech))
        runs = {}
        for cmd in (['validate', 'mech.json'], ['simulate', 'mech.json', '--out', 'path.csv']):
            p = subprocess.run([sys.executable, '-I', 'linkage.py', *cmd], capture_output=True, text=True, cwd=tmp, timeout=120)
            if p.returncode:
                raise RuntimeError(p.stderr)
            runs[cmd[0]] = json.loads(p.stdout)
        path = np.loadtxt(Path(tmp) / 'path.csv', delimiter=',', skiprows=1)
    q = q0.copy(); err = 0.; worst = None
    for k, (x, y) in enumerate(path):
        theta = 2 * math.pi * k / len(path)
        q, _, _ = m.position(theta, q)
        native = pt(q, 'rocker', jr[2]['anchor_b_m'])
        e = float(np.hypot(native[0] - x, native[1] - y))
        if e > err:
            err, worst = e, k
    print(json.dumps({'skill_repo': 'BaratiLab/mechanical-engineering-skills', 'commit': head,
                      'script_sha256': hashlib.sha256(src.read_bytes()).hexdigest(), 'mechanism': mech,
                      'skill_validate': runs['validate'], 'angles': len(path), 'max_effector_error_m': err,
                      'worst_angle_index': worst, 'limit_m': LIMIT_M, 'passed': err <= LIMIT_M}, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
