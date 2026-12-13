"""Process boundary for optional external engineering backends (E017+).

Heavy tools live in separate execution profiles (own interpreter, own native
libraries) and are reached through small JSON workers in mechforge/workers/.
The core never imports them. Each worker reads one JSON request on stdin and
prints one JSON result on stdout; stderr, exit code, wall time and the exact
worker source hash are retained by the caller.

Profile interpreters are located, in order, from:
  MECHFORGE_PYTHON_<PROFILE>  (explicit interpreter path)
  MECHFORGE_ENV_ROOT/envs/mf-<profile>/bin/python  (micromamba/conda root)
  MECHFORGE_ENV_ROOT/envs/mf-<profile>/python.exe  (Windows)
See docs/EXECUTION_PROFILES.md for the reproducible environment definitions.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

WORKERS = Path(__file__).with_name('workers')

# Declared capabilities. Availability is discovered at run time, never assumed.
BACKENDS = {
    'chrono': {'profile': 'dynamics', 'module': 'pychrono', 'worker': 'chrono_planar.py',
               'capabilities': ['planar_rigid_multibody_forward', 'planar_prescribed_speed_inverse',
                                'joint_reactions', 'ideal_angle_ratio_via_shafts'],
               'units': 'SI (m, kg, s, N, N*m, rad)', 'frames': 'MechForge planar x/y -> Chrono X/Y, rotation about +Z'},
    'cq_gears': {'profile': 'cad', 'module': 'cq_gears', 'worker': 'cq_gear_pair.py',
                 'capabilities': ['involute_spur_solid', 'mass_properties', 'step_export', 'mesh_interference_sampling'],
                 'units': 'mm inside the worker, SI at the boundary', 'frames': 'gear axis +Z, driver at origin, driven on +X'},
    'cq_warehouse': {'profile': 'cad', 'module': 'cq_warehouse', 'worker': 'cq_components.py',
                     'capabilities': ['bearing_solids', 'fastener_solids', 'table_dimensions', 'step_export'],
                     'units': 'mm inside the worker, SI at the boundary', 'frames': 'part axis +Z'},
    'gmsh_calculix': {'profile': 'structural', 'module': 'gmsh', 'executables': ['ccx'],
                      'worker': 'fem_solid.py',
                      'capabilities': ['step_import', 'tetra_mesh_order2', 'linear_static_solid', 'reactions'],
                      'units': 'SI (m, N, Pa)', 'frames': 'CAD global frame; STEP read in mm and scaled to m'},
    'fcl': {'profile': 'cad', 'module': 'fcl', 'worker': 'fcl_sweep.py',
            'capabilities': ['mesh_distance', 'mesh_collision', 'certified_rotation_sweep', 'continuous_collision'],
            'units': 'mm inside the worker, SI at the boundary', 'frames': 'body a on world Z, body b on +X, both rotate about +Z'},
    'optimization': {'profile': 'optimization', 'module': 'pymoo', 'worker': 'opt_tools.py',
                     'capabilities': ['nsga2_tabulated', 'sobol_sensitivity', 'gradient_sizing', 'graph_topology', 'linear_control'],
                     'units': 'SI (m, N, Pa, s)', 'frames': 'none (scalar design data)'},
    'ross': {'profile': 'structural', 'module': 'ross', 'worker': 'ross_rotor.py',
             'capabilities': ['rotor_modal', 'campbell', 'critical_speeds'], 'notes': 'ross-rotordynamics 3.0.0 pulls ccp-performance (CoolProp, ctREFPROP, google-generativeai) though none is used here',
             'units': 'SI (m, kg, N/m, rad/s)', 'frames': 'shaft axis along local z (ROSS convention)'},
}


def interpreter(profile):
    explicit = os.environ.get('MECHFORGE_PYTHON_' + profile.upper())
    if explicit:
        return Path(explicit)
    root = os.environ.get('MECHFORGE_ENV_ROOT')
    if root:
        prefix = Path(root) / 'envs' / ('mf-' + profile)
        return prefix / 'python.exe' if sys.platform == 'win32' else prefix / 'bin' / 'python'
    return None


def _profile_path(py, inherited):
    """Find native executables and DLLs without activating a conda environment."""
    folders = [py.parent]
    if sys.platform == 'win32':
        for folder in (py.parent / 'Library' / 'bin',
                       py.parent / 'Library' / 'mingw-w64' / 'bin'):
            if folder.is_dir():
                folders.append(folder)
    return os.pathsep.join([*(str(folder) for folder in folders), inherited])


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def parse_stdout(text):
    """Return (object, trailing) for worker stdout that starts with one JSON object.

    Text after the object is returned, never accepted silently: on Windows a native library with its
    own C runtime (CoolProp, via ROSS) flushes a notice to the original stdout at process exit, past
    the worker's fd 1 redirect. Anything before the object, or a non-object, raises JSONDecodeError.
    """
    stripped = text.lstrip()
    obj, end = json.JSONDecoder().raw_decode(stripped)  # raises on empty or leading noise
    if not isinstance(obj, dict):
        raise json.JSONDecodeError('worker stdout must start with a JSON object', stripped, 0)
    return obj, stripped[end:].strip()


def run_worker(profile, worker, payload, timeout_s):
    """Execute one worker; never raises for backend failures, returns a typed status."""
    py = interpreter(profile)
    source = WORKERS / worker
    record = {'profile': profile, 'worker': worker, 'worker_sha256': sha256(source),
              'interpreter': str(py) if py else None, 'timeout_s': timeout_s}
    if py is None or not py.exists():
        record.update(status='unavailable', reason='profile interpreter not configured or missing')
        return record
    env = {k: v for k, v in os.environ.items() if not k.startswith('PYTHON')}
    env['OMP_NUM_THREADS'] = env.get('OMP_NUM_THREADS', '1')
    env['PATH'] = _profile_path(py, env.get('PATH', ''))
    started = time.perf_counter()
    try:
        # -I: isolated mode; the worker is a standalone file and imports nothing from MechForge.
        # Fresh empty working directory: some native dependencies probe the CWD for shared
        # libraries (CoolProp looks for librefprop.so there), so never run them from the repo.
        with tempfile.TemporaryDirectory(prefix='mf-worker-') as cwd:
            proc = subprocess.run([str(py), '-I', str(source)], input=json.dumps(payload, allow_nan=False),
                                  capture_output=True, text=True, timeout=timeout_s, env=env, cwd=cwd)
    except subprocess.TimeoutExpired as exc:
        record.update(status='timeout', wall_time_s=time.perf_counter() - started,
                      stderr=(exc.stderr or '')[-4000:] if isinstance(exc.stderr, str) else '')
        return record
    record.update(wall_time_s=time.perf_counter() - started, exit_code=proc.returncode,
                  stderr=proc.stderr[-4000:])
    if proc.returncode != 0:
        record.update(status='error')
        return record
    try:
        output, trailing = parse_stdout(proc.stdout)
        record.update(status='executed', output=output)
        if trailing:
            record['stdout_trailing'] = trailing[-2000:]
    except json.JSONDecodeError:
        record.update(status='error', reason='worker produced non-JSON stdout', stdout_tail=proc.stdout[-2000:])
    return record


def run_worker_loop(profile, worker, job, answer, timeout_s):
    """Run an interactive worker (JSON lines): send job, answer each request with answer(msg), until 'done'.

    Used where the external tool must call back into MechForge inside its own loop (E039, pymoo
    asking for objectives). Same isolation as run_worker; never raises for backend failures.
    """
    py = interpreter(profile)
    source = WORKERS / worker
    record = {'profile': profile, 'worker': worker, 'worker_sha256': sha256(source),
              'interpreter': str(py) if py else None, 'timeout_s': timeout_s, 'requests': 0}
    if py is None or not py.exists():
        record.update(status='unavailable', reason='profile interpreter not configured or missing')
        return record
    env = {k: v for k, v in os.environ.items() if not k.startswith('PYTHON')}
    env['OMP_NUM_THREADS'] = env.get('OMP_NUM_THREADS', '1')
    env['PATH'] = _profile_path(py, env.get('PATH', ''))
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix='mf-worker-') as cwd, tempfile.TemporaryFile(mode='w+') as err:
        proc = subprocess.Popen([str(py), '-I', str(source)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err,
                                text=True, env=env, cwd=cwd, bufsize=1)
        timer = threading.Timer(timeout_s, proc.kill); timer.start()
        try:
            proc.stdin.write(json.dumps(job, allow_nan=False) + '\n'); proc.stdin.flush()
            while True:
                line = proc.stdout.readline()
                if not line:
                    break
                msg = json.loads(line)
                if msg.get('type') == 'done':
                    record['output'] = msg
                    break
                record['requests'] += 1
                proc.stdin.write(json.dumps(answer(msg), allow_nan=False) + '\n'); proc.stdin.flush()
            proc.stdin.close(); proc.wait()
        except (BrokenPipeError, json.JSONDecodeError, ValueError) as exc:
            proc.kill(); proc.wait(); record['reason'] = type(exc).__name__ + ': ' + str(exc)[:500]
        finally:
            timed_out = not timer.is_alive() and proc.returncode not in (0, None) and 'output' not in record
            timer.cancel()
            for pipe in (proc.stdin, proc.stdout):
                if pipe and not pipe.closed:
                    pipe.close()
        err.seek(0); record['stderr'] = err.read()[-4000:]
    record.update(wall_time_s=time.perf_counter() - started, exit_code=proc.returncode)
    if 'output' in record and proc.returncode == 0:
        record['status'] = 'executed'
    else:
        record['status'] = 'timeout' if timed_out else 'error'
    return record


PROBE = r'''
import importlib, importlib.metadata, json, os, shutil, sys
sys.stdout.flush(); _saved = os.dup(1); os.dup2(2, 1)  # native import noise to stderr
mods = json.loads(sys.argv[1]); exes = json.loads(sys.argv[2]); out = {'python': sys.version.split()[0]}
for m in mods:
    try:
        importlib.import_module(m); found = True; err = None
    except Exception as exc:
        found = False; err = type(exc).__name__ + ': ' + str(exc)[:300]
    try: ver = importlib.metadata.version(m)
    except Exception: ver = None
    out[m] = {'importable': found, 'version': ver, 'error': err}
for e in exes: out[e] = {'path': shutil.which(e)}
sys.stdout.flush(); os.dup2(_saved, 1)
print(json.dumps(out)); sys.stdout.flush(); os._exit(0)
'''


def probe():
    """Effective availability per backend: interpreter exists, module imports, executables resolve."""
    result = {}
    for name, desc in BACKENDS.items():
        py = interpreter(desc['profile'])
        entry = {k: desc[k] for k in ('profile', 'capabilities', 'units', 'frames')}
        if py is None or not py.exists():
            entry['status'] = 'unavailable'; entry['reason'] = 'profile interpreter not configured'
        else:
            exes = desc.get('executables', [])
            env = dict(os.environ)
            env['PATH'] = _profile_path(py, env.get('PATH', ''))
            try:
                with tempfile.TemporaryDirectory(prefix='mf-probe-') as cwd:
                    proc = subprocess.run([str(py), '-I', '-c', PROBE, json.dumps([desc['module']]), json.dumps(exes)],
                                          capture_output=True, text=True, timeout=120, env=env, cwd=cwd)
                info, trailing = parse_stdout(proc.stdout)
                ok = info[desc['module']]['importable'] and all(info[e]['path'] for e in exes)
                entry.update(status='available' if ok else 'unavailable', detail=info)
                if trailing:
                    entry['stdout_trailing'] = trailing[-2000:]
            except (subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
                entry.update(status='unavailable', reason=type(exc).__name__)
        result[name] = entry
    return result


if __name__ == '__main__':
    print(json.dumps(probe(), indent=2, sort_keys=True))
