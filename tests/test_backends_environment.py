"""Profile discovery and child PATH tests; no installed profiles required."""
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from mechforge import backends


class _FakeProc:
    """Minimal stand-in for run_worker_loop's Popen: answers one job with 'done'."""

    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs
        self.returncode = None
        self.stdin = io.StringIO()
        self.stdout = io.StringIO(json.dumps({'type': 'done', 'x': 1}) + '\n')

    def wait(self, timeout=None):
        self.returncode = 0

    def kill(self):
        self.returncode = -9


class ProfileEnvironment(unittest.TestCase):
    def test_interpreter_layout_and_explicit_precedence(self):
        with patch.dict(os.environ, {'MECHFORGE_ENV_ROOT': 'root'}, clear=True):
            for platform, suffix in [('win32', Path('python.exe')),
                                     ('linux', Path('bin/python'))]:
                with self.subTest(platform=platform), patch.object(backends.sys, 'platform', platform):
                    self.assertEqual(backends.interpreter('dynamics'),
                                     Path('root/envs/mf-dynamics') / suffix)
                    with patch.dict(os.environ, {'MECHFORGE_PYTHON_DYNAMICS': 'explicit/python'}):
                        self.assertEqual(backends.interpreter('dynamics'), Path('explicit/python'))
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(backends.interpreter('dynamics'))

    def test_path_includes_only_existing_windows_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            py = Path(tmp) / 'python.exe'
            library = py.parent / 'Library/bin'
            mingw = py.parent / 'Library/mingw-w64/bin'
            with patch.object(backends.sys, 'platform', 'win32'):
                self.assertEqual(backends._profile_path(py, 'original'),
                                 str(py.parent) + os.pathsep + 'original')
                library.mkdir(parents=True)
                mingw.parent.mkdir(parents=True)
                mingw.touch()  # A file with the expected name is not a DLL directory.
                self.assertEqual(backends._profile_path(py, 'original'),
                                 os.pathsep.join([str(py.parent), str(library), 'original']))
                mingw.unlink()
                mingw.mkdir()
                self.assertEqual(backends._profile_path(py, ''),
                                 os.pathsep.join([str(py.parent), str(library), str(mingw), '']))
            with patch.object(backends.sys, 'platform', 'linux'):
                self.assertEqual(backends._profile_path(py, 'original'),
                                 str(py.parent) + os.pathsep + 'original')

    def test_worker_and_probe_receive_profile_path_without_mutating_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            py = Path(tmp) / 'python.exe'
            py.touch()
            folders = [py.parent, py.parent / 'Library/bin', py.parent / 'Library/mingw-w64/bin']
            for folder in folders[1:]:
                folder.mkdir(parents=True)
            environment = {'PATH': 'original', 'PYTHONPATH': 'unwanted',
                           'MECHFORGE_PYTHON_DYNAMICS': str(py)}
            expected = os.pathsep.join([*(str(folder) for folder in folders), 'original'])
            with patch.dict(os.environ, environment, clear=True), \
                    patch.object(backends.sys, 'platform', 'win32'), \
                    patch.object(backends.subprocess, 'run') as run:
                run.return_value = subprocess.CompletedProcess([], 0, '{}', '')
                result = backends.run_worker('dynamics', 'chrono_planar.py', {}, 1)
                self.assertEqual(result['status'], 'executed')
                child = run.call_args.kwargs['env']
                self.assertEqual(child['PATH'], expected)
                self.assertNotIn('PYTHONPATH', child)
                self.assertEqual(child['OMP_NUM_THREADS'], '1')
                run.return_value.stdout = json.dumps({'pychrono': {'importable': True}})
                with patch.object(backends, 'BACKENDS', {'chrono': backends.BACKENDS['chrono']}):
                    self.assertEqual(backends.probe()['chrono']['status'], 'available')
                self.assertEqual(run.call_args.kwargs['env']['PATH'], expected)
                self.assertEqual(dict(os.environ), environment)

    def test_loop_worker_receives_profile_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            py = Path(tmp) / 'python.exe'
            py.touch()
            library = py.parent / 'Library/bin'
            folders = [py.parent, library]
            library.mkdir(parents=True)
            environment = {'PATH': 'original', 'PYTHONPATH': 'unwanted',
                           'MECHFORGE_PYTHON_OPTIMIZATION': str(py)}
            expected = os.pathsep.join([*(str(folder) for folder in folders), 'original'])
            created = []

            def factory(*args, **kwargs):
                created.append(_FakeProc(*args, **kwargs))
                return created[-1]

            with patch.dict(os.environ, environment, clear=True), \
                    patch.object(backends.sys, 'platform', 'win32'), \
                    patch.object(backends.subprocess, 'Popen', factory):
                result = backends.run_worker_loop('optimization', 'pymoo_loop.py', {}, lambda msg: {}, 1)
                self.assertEqual(result['status'], 'executed')
                self.assertEqual(created[0].kwargs['env']['PATH'], expected)
                self.assertNotIn('PYTHONPATH', created[0].kwargs['env'])
                self.assertEqual(dict(os.environ), environment)


if __name__ == '__main__':
    unittest.main()
