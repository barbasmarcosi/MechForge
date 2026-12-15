"""Sample simultaneous resident memory across a benchmark process tree."""
from collections import defaultdict
import os
import subprocess
from threading import Event, Thread


def _posix_snapshot():
    with subprocess.Popen(['ps', '-axo', 'pid=,ppid=,rss='], text=True, stdout=subprocess.PIPE) as observer:
        try:
            process_list, _ = observer.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            observer.kill()
            observer.communicate()
            raise
        if observer.returncode:
            raise subprocess.CalledProcessError(observer.returncode, observer.args)
    residents, parents = {}, {}
    for row in process_list.splitlines():
        pid, parent, kib = map(int, row.split())
        if pid != observer.pid:
            parents[pid] = parent
            residents[pid] = kib * 1024
    return parents, residents.get


def _windows_reader():
    from ctypes import POINTER, Structure, WinDLL, WinError, byref, c_size_t, c_void_p, sizeof
    from ctypes.wintypes import BOOL, DWORD, HANDLE, LONG, WCHAR

    class ProcessEntry(Structure):
        _fields_ = [('size', DWORD), ('usage', DWORD), ('pid', DWORD), ('heap', c_size_t),
                    ('module', DWORD), ('threads', DWORD), ('parent', DWORD),
                    ('priority', LONG), ('flags', DWORD), ('name', WCHAR * 260)]

    class MemoryCounters(Structure):
        _fields_ = [('size', DWORD), ('faults', DWORD), ('peak_working_set', c_size_t),
                    ('working_set', c_size_t), ('other_counters', c_size_t * 6)]

    api = WinDLL('kernel32', use_last_error=True)
    api.CreateToolhelp32Snapshot.argtypes = [DWORD, DWORD]
    api.CreateToolhelp32Snapshot.restype = HANDLE
    for function in (api.Process32FirstW, api.Process32NextW):
        function.argtypes = [HANDLE, POINTER(ProcessEntry)]
        function.restype = BOOL
    api.OpenProcess.argtypes = [DWORD, BOOL, DWORD]
    api.OpenProcess.restype = HANDLE
    api.CloseHandle.argtypes = [HANDLE]
    api.CloseHandle.restype = BOOL
    api.K32GetProcessMemoryInfo.argtypes = [HANDLE, POINTER(MemoryCounters), DWORD]
    api.K32GetProcessMemoryInfo.restype = BOOL

    def resident(pid):
        handle = api.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return None
        try:
            counters = MemoryCounters(size=sizeof(MemoryCounters))
            if api.K32GetProcessMemoryInfo(handle, byref(counters), counters.size):
                return counters.working_set
            return None
        finally:
            api.CloseHandle(handle)

    def snapshot():
        handle = api.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
        if handle == c_void_p(-1).value:
            raise WinError()
        try:
            entry = ProcessEntry(size=sizeof(ProcessEntry))
            parents = {}
            present = api.Process32FirstW(handle, byref(entry))
            while present:
                parents[entry.pid] = entry.parent
                present = api.Process32NextW(handle, byref(entry))
            return parents, resident
        finally:
            api.CloseHandle(handle)

    return snapshot


def _tree_memory(root_pid, snapshot):
    parents, resident = snapshot()
    children = defaultdict(list)
    for pid, parent in parents.items():
        children[parent].append(pid)
    pids = {root_pid}
    frontier = [root_pid]
    for member in frontier:
        for child in children[member]:
            if child not in pids:
                pids.add(child)
                frontier.append(child)
    readings = [resident(pid) for pid in pids]
    missing = sum(value is None for value in readings)
    return sum(value for value in readings if value is not None), len(pids), missing


class ProcessMemory:
    """Maximum of sampled tree resident sums, including interpreter and solver children."""

    def __init__(self, interval_s=.05):
        self.interval_s = interval_s
        self.samples = 0
        self.incomplete_samples = 0
        self.max_processes = 0
        self.peak_bytes = None
        self.error = None
        self._stop = Event()
        self._thread = Thread(target=self._sample, daemon=True)

    def _sample(self):
        try:
            snapshot = _windows_reader() if os.name == 'nt' else _posix_snapshot
            while True:
                total, count, missing = _tree_memory(os.getpid(), snapshot)
                self.samples += 1
                self.max_processes = max(self.max_processes, count)
                if missing:
                    self.incomplete_samples += 1
                if missing < count:
                    self.peak_bytes = max(self.peak_bytes or 0, total)
                if self._stop.wait(self.interval_s):
                    break
        except (OSError, AttributeError, ValueError, subprocess.SubprocessError) as exc:
            self.error = f'{type(exc).__name__}: {exc}'

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *_):
        self._stop.set()
        self._thread.join()

    def report(self):
        return {'method': 'sampled_sum_resident_bytes', 'source': 'Win32 working set' if os.name == 'nt' else 'ps RSS',
                'target_interval_s': self.interval_s, 'samples': self.samples,
                'incomplete_samples': self.incomplete_samples, 'max_processes_seen': self.max_processes,
                'error': self.error}
