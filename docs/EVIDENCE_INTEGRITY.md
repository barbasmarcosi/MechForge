# Run integrity across platforms

Run `python -m mechforge.audit_evidence` from the repository root, or pass a different
tree as its first argument. This reads each discovered `manifest.json` and invokes the
same artifact check as `python -m mechforge.run verify RUN`. Exit 1 means at least one
run is incomplete or invalid, or no manifests were found. The JSON report lists
failures by directory. A missing entire run cannot be detected by discovery alone.
Compare counts with the revision being audited.

## Baseline at bcd2f58, 2026-12-13

Windows 11, Git 2.51.0.windows.1 with automatic CRLF conversion, CPython 3.13.14.
The initial checkout differed from Git in 307 of 343 present artifacts, including the
E045 request and result. A comparison against the unconverted Git archive showed
that all 343 stored files had their declared SHA-256. After refreshing the checkout
with the new Git attributes, the working tree audit reported 68 of 69 valid runs.
Of 373 expected artifacts, 343 matched, 30 were missing, none were modified and
none unexpected. The audit correctly exits 1 for this baseline.

The [E019 run](../evidence/e019-gmsh-calculix/README.md) intentionally omits the
input, mesh and results files for five cases at two finer resolutions. Its original
manifest retains all 30 hashes. With the CAD and structural profiles installed,
`python -m mechforge.fem_examples run build/e019-reproduction` creates a separate
run. Check its manifest and compare the outputs with the originals. Regeneration
does not guarantee identical bytes.

## Preservation rules

- Git leaves all bytes under `evidence/` untouched and checks out solver Python
  sources with LF. Existing checkouts may retain old line endings. Use a fresh
  clone to audit without overwriting local edits.
- New run manifests use slash-separated relative paths. Verification accepts legacy
  Windows separators and rejects colliding names. Hashes cover raw bytes, including
  line endings. Keep solver output out of text editors and avoid text-mode copies.
- The audit checks unsigned artifacts against their local manifest. It does not
  authenticate the manifest, match historical source hashes to current code,
  inspect unmanifested experiments, run a solver or establish physical validity.
- STEP bytes are not reproducible across runs: OCCT writes export metadata into the file.
  A recorded SHA-256 identifies the committed artifact; the numeric checks in the report are
  what a rerun reproduces. E053 records both facts explicitly.
