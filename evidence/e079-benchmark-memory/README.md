# E079 — Benchmark process-tree memory instrumentation

The E026 runner records the largest observed sum of resident bytes for the
benchmark interpreter and its running solver descendants. On Windows the
collector enumerates the process tree and reads the current working set. On
POSIX the collector uses the resident sizes reported by `ps`, excluding
the collector subprocess. The record includes the target sampling interval,
observed process count, incomplete samples and any instrumentation error.
[Windows process snapshots](https://learn.microsoft.com/en-us/windows/desktop/api/tlhelp32/nf-tlhelp32-createtoolhelp32snapshot)
· [Windows process memory counters](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters)

The local Windows instrumentation probe starts a nested child that allocates
24 MiB and holds it for 0.8 s. It observed a one-process baseline of 17,272,832
bytes and a peak sampled sum of 86,966,272 bytes with up to five processes.
All 13 probe samples had readings for every process found. A focused test
also verifies that processes outside the tree are excluded and unreadable
descendants are recorded. This is an instrumentation probe. The frozen
protocol and case selection remain unchanged.

The sample interval is a target. Short-lived allocations may occur between
samples, and resident shared pages can appear in more than one process.
Reports without any reading retain the reason for the unavailable metric.
The POSIX implementation still needs a local execution check.

```powershell
build/cad/Scripts/python.exe -m unittest discover -s tests -p test_process_memory.py -v
```

[Recorded Windows probe](probe.json)
