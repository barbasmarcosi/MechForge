import subprocess
import sys
import time
import unittest

from mechforge.process_memory import ProcessMemory, _tree_memory


class BenchmarkMemory(unittest.TestCase):
    def test_only_descendants_count_and_unreadable_processes_are_reported(self):
        parents = {1: 0, 2: 1, 3: 2, 4: 0}
        residents = {1: 100, 2: 50, 4: 900}
        self.assertEqual(_tree_memory(1, lambda: (parents, residents.get)), (150, 3, 1))

    @unittest.skipUnless(sys.platform in {'win32', 'linux', 'darwin'}, 'Requires a process snapshot backend')
    def test_measures_resident_allocation_in_grandchild(self):
        mebibytes = 24
        child_code = f'import time; data = bytearray([1]) * ({mebibytes} * 2**20); time.sleep(.8)'
        relay_code = f'import subprocess, sys; subprocess.run([sys.executable, "-c", {child_code!r}], check=True)'
        with ProcessMemory() as baseline:
            time.sleep(.12)
        with ProcessMemory() as probe:
            subprocess.run([sys.executable, '-c', relay_code], check=True, timeout=8)
        self.assertIsNone(baseline.error)
        self.assertIsNone(probe.error)
        self.assertGreaterEqual(probe.max_processes, 3)
        self.assertGreaterEqual(probe.peak_bytes - baseline.peak_bytes, mebibytes * 2**20)
