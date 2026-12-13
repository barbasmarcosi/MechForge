"""Worker stdout parsing: one leading JSON object; native noise after it is kept, not accepted silently.

On Windows, CoolProp (pulled in by ROSS through ccp) writes a REFPROP notice from its own C runtime,
which the worker's fd 1 redirect does not reach; the runtime flushes it at process exit, after the JSON.
"""
import json
import unittest

from mechforge import backends


class ParseStdout(unittest.TestCase):
    def test_plain_json(self):
        self.assertEqual(backends.parse_stdout('{"a": 1}\n'), ({'a': 1}, ''))

    def test_trailing_native_noise_is_returned(self):
        noise = 'Good news: It is possible to use REFPROP on your system!\nCOOLPROP_REFPROP_ROOT: ?\n'
        out, trailing = backends.parse_stdout(json.dumps({'ok': True}) + '\n' + noise)
        self.assertEqual(out, {'ok': True})
        self.assertEqual(trailing, noise.strip())

    def test_leading_noise_is_rejected(self):
        with self.assertRaises(json.JSONDecodeError):
            backends.parse_stdout('noise before\n{"a": 1}\n')

    def test_empty_and_non_object_rejected(self):
        for text in ('', '   \n', '[1, 2]\n', '"text"\n'):
            with self.assertRaises(json.JSONDecodeError):
                backends.parse_stdout(text)


if __name__ == '__main__':
    unittest.main()
