"""E017 Chrono slice: process-boundary PyChrono adapter.

Tests that need PyChrono are skipped unless the 'dynamics' profile interpreter is available
(MECHFORGE_PYTHON_DYNAMICS or MECHFORGE_ENV_ROOT/envs/mf-dynamics). The unavailable path is
always tested, because a missing backend must be reported, never silently replaced.
"""
import math
import os
import unittest

from mechforge import backends, chrono_dynamics, chrono_examples

HAVE_CHRONO = backends.probe().get('chrono', {}).get('status') == 'available'


class Unavailable(unittest.TestCase):
    def test_missing_interpreter_reports_backend_unavailable(self):
        old = {k: os.environ.get(k) for k in ('MECHFORGE_PYTHON_DYNAMICS', 'MECHFORGE_ENV_ROOT')}
        os.environ['MECHFORGE_PYTHON_DYNAMICS'] = '/nonexistent/python'
        try:
            r = chrono_dynamics.search(chrono_examples.forward_request(chrono_examples.rotor(), dt=.002, steps=5, torque=.04))
        finally:
            for k, v in old.items():
                if v is None: os.environ.pop(k, None)
                else: os.environ[k] = v
        self.assertEqual(r['summary']['status'], 'backend_unavailable')
        self.assertFalse(r.get('chrono_rows'))


@unittest.skipUnless(HAVE_CHRONO, 'dynamics profile (PyChrono) not installed')
class WithChrono(unittest.TestCase):
    def test_rotor_matches_closed_form(self):
        # I = 0.02, T = 0.04, c = 0.01, w0 = 1: w(t) = 4 - 3 exp(-0.5 t)
        req = chrono_examples.forward_request(chrono_examples.rotor(), dt=.002, steps=100, torque=.04)
        r = chrono_dynamics.search(req)
        self.assertEqual(r['summary']['status'], 'comparison_passed', r['summary'])
        for row in r['chrono_rows']:
            t = row['time_s']
            self.assertAlmostEqual(row['v'][2], 4 - 3 * math.exp(-.5 * t), delta=1e-6)

    def test_prescribed_fourbar_torque_and_reactions(self):
        req = chrono_examples.prescribed_request(chrono_examples.fourbar(), samples=72)
        r = chrono_dynamics.search(req)
        self.assertEqual(r['summary']['status'], 'comparison_passed', r['summary'])
        self.assertLess(r['summary']['max_errors']['driver_torque_nm'], 1e-5)


if __name__ == '__main__':
    unittest.main()
