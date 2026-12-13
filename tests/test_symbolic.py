"""E023 symbolic_crosscheck: native dynamics vs SymPy Mechanics / PyDy (sympy and pydy optional)."""
import copy
import math
import unittest

from mechforge import chrono_examples, symbolic

try:
    import sympy  # noqa: F401
    import pydy  # noqa: F401
    HAVE = True
except ImportError:
    HAVE = False


class Guards(unittest.TestCase):
    def test_nan_never_passes(self):
        self.assertEqual(symbolic._mx(0., float('nan')), math.inf)

    def test_unknown_family_rejected(self):
        mech = chrono_examples.rotor(); mech['bodies'][0]['id'] = 'arm'
        with self.assertRaises(ValueError):
            symbolic.family(mech)


@unittest.skipUnless(HAVE, 'sympy and pydy not installed in this interpreter')
class WithSympy(unittest.TestCase):
    def test_prescribed_and_pendulum_cases_pass(self):
        cases = chrono_examples.cases()
        spec = {'trajectory_refinement': 10, 'cases': []}
        for cid in ('forward_pendulum', 'prescribed_fourbar', 'prescribed_slider_crank', 'prescribed_scotch_yoke', 'prescribed_geared_yoke'):
            req = cases[cid][1]
            if req['mode'] == 'forward':
                spec['cases'].append({'id': cid, 'mode': 'forward', 'forward': req['forward']})
            else:
                spec['cases'].append({'id': cid, 'mode': 'prescribed_speed', 'mechanism': req['mechanism'], 'rpm': req['rpm'], 'samples': req['samples']})
        r = symbolic.search(spec)
        self.assertEqual(r['summary']['status'], 'checks_passed', r['summary'])
        self.assertTrue(any('pydy_vs_native' in c['check'] for c in r['checks']))

    def test_wrong_inertia_in_the_symbolic_model_is_caught(self):
        from mechforge.planar import Mechanism
        req = chrono_examples.cases()['prescribed_fourbar'][1]
        rows = Mechanism(req['mechanism']).simulate(req['rpm'], req['samples'])['rows']
        wrong = copy.deepcopy(req['mechanism']); wrong['bodies'][1]['inertia_kg_m2'] *= 1.01
        ok = symbolic.check_prescribed(req['mechanism'], req['rpm'], rows)
        bad = symbolic.check_prescribed(wrong, req['rpm'], rows)
        self.assertTrue(all(c['passed'] for c in ok))
        self.assertFalse(next(c for c in bad if c['check'] == 'driver_torque_error_nm')['passed'])


if __name__ == '__main__':
    unittest.main()
