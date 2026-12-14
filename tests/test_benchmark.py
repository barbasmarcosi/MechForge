"""Coverage scoring keeps unresolved and rejected requirements in the record."""
import unittest

from mechforge.benchmark import _check_definition, _criterion


class BenchmarkScoring(unittest.TestCase):
    def test_metric_can_identify_a_named_typed_output(self):
        check = {'kind': 'metric', 'case': 'requirement', 'output': 'shaft',
                 'metric': 'speed_rpm', 'bounds': {'min': -121., 'max': -119.}}
        result = {'winner': {'cases': [{'id': 'requirement', 'metrics': {'outputs': {
            'shaft': {'speed_rpm': -120.}, 'motor': {'speed_rpm': 60.},
        }}}]}}
        self.assertEqual(_criterion(check, result), ('verified', -120.))
        self.assertEqual(_criterion({**check, 'output': 'missing'}, result), ('verification_pending', None))

    def test_missing_and_unsupported_criteria_do_not_pass(self):
        self.assertEqual(_criterion({'kind': 'unsupported', 'reason': 'spatial assembly'}, {}),
                         ('unsupported', 'spatial assembly'))
        check = {'kind': 'stage', 'stage': 'chrono_case_1'}
        self.assertEqual(_criterion(check, {}), ('verification_pending', None))
        result = {'stages': [{**check, 'status': 'backend_unavailable', 'evidence': '02-chrono/result.json'}]}
        self.assertEqual(_criterion(check, result), ('backend_unavailable', '02-chrono/result.json'))

    def test_metric_scoring_uses_frozen_bounds_and_rejects_reversed_bounds(self):
        metric = {'id': 'stroke', 'hard': True, 'kind': 'metric', 'case': 'nominal', 'metric': 'stroke_m',
                  'bounds': {'min': .039, 'max': .041}}
        record = {'protocol_version': 1, 'split': 'held_out', 'architecture': 'fixture',
                  'selected_by': 'test fixture', 'human_interventions': 'test fixture', 'criteria': [metric]}
        _check_definition(record)
        result = {'winner': {'cases': [{'id': 'nominal', 'metrics': {'stroke_m': .038}}]}}
        self.assertEqual(_criterion(metric, result), ('failed', .038))
        metric['bounds'] = {'min': .041, 'max': .039}
        with self.assertRaisesRegex(ValueError, 'Invalid criterion'):
            _check_definition(record)
