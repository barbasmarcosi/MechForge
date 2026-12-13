"""Create isolated local profiles or exercise their real optional integration tests."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
SUITES = {
    'cad': ('cad', 'gear_cad', 'components', 'collision', 'symbolic'),
    'optimization': ('complementary', 'moo'),
}


def interpreter(directory):
    return directory / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')


def create(name, directory):
    # Never ask uv to recreate or clear an existing environment.
    directory.mkdir(parents=True, exist_ok=False)
    subprocess.run(['uv', 'venv', '--python', '3.13.14', directory], check=True)
    install = ['uv', 'pip', 'install', '--python', interpreter(directory)]
    if name == 'cad':
        if os.name == 'nt':
            install.extend(['-c', 'constraints-cad-windows.txt'])
        subprocess.run(install + ['-r', 'requirements-external.txt', '-r', 'requirements-cad.txt',
                                  'cadquery-ocp==7.9.3.1.1'], check=True)
        subprocess.run(install + ['-r', 'requirements-cad-tools.txt'], check=True)
        # Follow requirements-cad-tools.txt. Only the pure Python PyDy path is exercised.
        subprocess.run(install + ['--no-deps', 'pydy==0.9.4', 'packaging==26.4'], check=True)
        subprocess.run(install + ['--no-deps', '--only-binary', ':all:', 'python-fcl==0.7.0.11'], check=True)
    else:
        subprocess.run(install + ['-r', 'requirements-optimization.txt'], check=True)


def check(name):
    # Optional integration tests normally skip when a dependency is missing.
    # A skip must fail this explicit profile check.
    suite = unittest.defaultTestLoader.loadTestsFromNames(
        ['tests.test_' + module for module in SUITES[name]])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return int(not result.testsRun or not result.wasSuccessful() or bool(result.skipped))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['create', 'check'])
    parser.add_argument('name', choices=SUITES)
    parser.add_argument('--folder', default='build', help='parent directory of isolated environments')
    args = parser.parse_args()
    directory = Path(args.folder).absolute() / args.name
    os.chdir(ROOT)
    if args.action == 'create':
        if directory.exists():
            parser.error(f'{directory} exists. Use check or choose a new --folder.')
        create(args.name, directory)
    py = interpreter(directory)
    if not py.is_file():
        parser.error(f'missing interpreter {py}')
    # Run only the requested profile in the child, regardless of the calling shell.
    env = {k: v for k, v in os.environ.items() if not k.startswith(('MECHFORGE_', 'PYTHON'))}
    env['MECHFORGE_PYTHON_' + args.name.upper()] = str(py)
    cmd = 'from tools.profiles import check; import sys; sys.exit(check(sys.argv[1]))'
    return subprocess.run([py, '-c', cmd, args.name], env=env, timeout=900).returncode


if __name__ == '__main__':
    sys.exit(main())
