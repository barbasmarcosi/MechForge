"""Axial certificates distinguish clear travel, collision witnesses and unknown passage."""
import importlib.util
import math
import unittest

from mechforge.axial_install import _classify, _plan, _sweep


class AxialInstall(unittest.TestCase):
    def test_precedence_reorders_trial_and_detects_conservative_cycle(self):
        routes = dict(driver='lower', driven='lower')
        collision = {'moving': 'driven', 'obstacle': 'driver', 'status': 'collision'}
        order, cycle, violations = _plan(routes, [collision], ['driver', 'driven'])
        self.assertEqual(order, ['driven', 'driver'])
        self.assertEqual(cycle, [])
        self.assertEqual(violations, [collision])
        uncertain = {'moving': 'driver', 'obstacle': 'driven', 'status': 'unresolved'}
        order, cycle, _ = _plan(routes, [collision, uncertain], ['driver', 'driven'])
        self.assertEqual(order, [])
        self.assertEqual(set(cycle), {'driver', 'driven'})

    @unittest.skipUnless(importlib.util.find_spec('cadquery'), 'CadQuery unavailable')
    def test_reports_exact_collision_between_clear_endpoints(self):
        import cadquery as cq
        moving = cq.Solid.makeCylinder(1., 1., (0, 0, 6))
        obstacle = cq.Solid.makeCylinder(.5, 1., (0, 0, 2))
        swept, missing, _ = _sweep(cq, moving, -6., (0, 0), 1., False, 1e-6)
        answer = _classify(moving, obstacle, swept, missing, -6., 1e-7)
        self.assertEqual(answer['status'], 'collision')
        self.assertAlmostEqual(answer['witness_translation_mm'], -4.)
        self.assertAlmostEqual(answer['witness_common_mm3'], math.pi/4)

    @unittest.skipUnless(importlib.util.find_spec('cadquery'), 'CadQuery unavailable')
    def test_prism_envelope_retains_the_through_bore(self):
        import cadquery as cq
        outer = cq.Solid.makeCylinder(2., 1., (0, 0, 6))
        inner = cq.Solid.makeCylinder(1., 1., (0, 0, 6))
        moving = outer.cut(inner)
        obstacle = cq.Solid.makeCylinder(.5, 1., (0, 0, 2))
        swept, missing, _ = _sweep(cq, moving, -6., (0, 0), 2., True, 1e-6)
        result = _classify(moving, obstacle, swept, missing, -6., 1e-7)
        self.assertEqual(result['status'], 'clear')
        self.assertAlmostEqual(result['bound_mm3'], 0.)
