"""E020 rotor_modal: ROSS vs native Euler-Bernoulli FE (structural profile optional)."""
import math
import unittest

from mechforge import backends, rotor_examples, rotor_modal

HAVE = backends.probe().get('ross', {}).get('status') == 'available'


class Native(unittest.TestCase):
    def test_native_fe_matches_closed_form(self):
        s = rotor_examples.SHAFT
        w = rotor_modal.native_eb_modes(s, [], rotor_examples.BEARINGS, 2)
        ref = (math.pi / s['length_m']) ** 2 * math.sqrt(s['young_pa'] * s['diameter_m'] ** 2 / 16 / s['density_kg_m3'])
        self.assertAlmostEqual(w[0] / ref, 1., delta=1e-4)

    def test_native_timoshenko_matches_exact_pinned_beam(self):
        # Exact simply supported Timoshenko beam (Cowper kappa), at rest and in forward synchronous whirl,
        # where the gyroscopic moment turns the rotary inertia term into -rho*I*w^2.
        import numpy as np
        from scipy.optimize import brentq
        L, d, E, nu, rho = .03, .005, 200e9, .3, 7850.
        A, I, G, k = math.pi * d * d / 4, math.pi * d ** 4 / 64, E / (2 * (1 + nu)), 6 * (1 + nu) / (7 + 6 * nu)
        shaft = dict(length_m=L, diameter_m=d, elements=40, young_pa=E, poisson=nu, density_kg_m3=rho)
        pins = [{'node': 0, 'stiffness_n_m': 1e16}, {'node': 40, 'stiffness_n_m': 1e16}]
        for forward, sign in ((False, 1.), (True, -1.)):
            fe = rotor_modal.native_timoshenko_modes(shaft, [], pins, 2, forward_whirl=forward)
            for n, tol in ((1, 1e-4), (2, 1e-3)):
                a = n * math.pi / L
                f = lambda w: (rho * A * w * w - k * G * A * a * a) * (sign * rho * I * w * w - E * I * a * a - k * G * A) - (k * G * A * a) ** 2
                ws = np.linspace(1., 5e5 * n * n, 20001); v = f(ws); i = int(np.argmax(v[:-1] * v[1:] < 0))
                exact = brentq(f, ws[i], ws[i + 1])
                self.assertAlmostEqual(fe[n - 1] / exact, 1., delta=tol)



@unittest.skipUnless(HAVE, 'structural profile with ROSS not installed')
class WithRoss(unittest.TestCase):
    def test_plain_shaft(self):
        r = rotor_modal.search(rotor_examples.request('plain_shaft')['spec'])
        self.assertEqual(r['summary']['status'], 'checks_passed', r['summary'])


if __name__ == '__main__':
    unittest.main()
