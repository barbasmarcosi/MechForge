# Benchmark protocol (roadmap E026)

Status: protocol v1 frozen 2026-12-13. **No benchmark source selected yet. No benchmark run.**

This file fixes how MechForge will be judged on requirements it was not developed against. It is
written before any source is picked so that the selection, the splits and the scoring cannot be
tuned to results. A change to this protocol needs a new version number, a dated reason, and must
come before any held-out case is run under it.

## 1. Sources

- Five mechanical system requirements, each written independently of MechForge and its authors,
  covering distinct architectures. Candidate domains are a reducer, a reciprocating machine, a
  manipulator, a pump and a handling or sorting machine. These are domains, not chosen sources.
- Acceptable: published design exercises, textbook design problems, standards examples, public
  competition briefs, or requirements written by a third party for this purpose.
- Each source is recorded before any implementation work on it, in `benchmarks/<id>/SOURCE.md`:
  - full citation or link, author, date and version;
  - licence, and whether the text may be copied into the repository (otherwise store a summary and
    the link only);
  - scope of the requirement, as written;
  - data the source does not give (loads, duty, materials, tolerances, environment). These are
    listed as missing and never filled in silently;
  - acceptance criteria as the source states them, and any criterion MechForge adds, marked as added.
- A source is rejected, with the reason recorded, when its requirements are too incomplete to
  judge a result, or when its licence forbids the use.

## 2. Splits

- A source is either development or held-out, decided when it is recorded and never changed.
- At least three of the five are held-out. Held-out requirements are read only to encode them in
  MechForge's request format, and the encoding is committed before the first held-out run.
- A held-out run is executed once with the code as committed. A failure stays in the record. Code
  changes made after a held-out failure are evaluated on new held-out cases, not on the same ones.

## 3. Per-case procedure

1. Encode the requirement as a MechForge request. Unsupported parts are listed, not dropped.
2. Commit the request, the declared tolerances and the expected checks.
3. Run `python -m mechforge.run execute`, then `verify`.
4. Run every independent check the result needs (external solver, closed form, second CAD reader),
   each declared in step 2.
5. Record the outcome in `benchmarks/<id>/RESULT.md` with links to the run folders.

## 4. What is reported

| measure | definition |
|---|---|
| coverage | parts of the requirement MechForge can express and check, out of all parts listed in SOURCE.md |
| verified result | a candidate whose every declared check ran and passed |
| hard-constraint violations | any returned candidate that breaks a stated limit (must be 0) |
| unsupported | requirement parts MechForge cannot express, with the reason |
| candidate quality | the source's own figures of merit where it gives them; otherwise none |
| cost | wall time, number of evaluations, peak memory, interpreter profiles used |
| reproducibility | a second execution from the committed request gives the same result hashes, or the difference is explained |
| independent evidence | which checks used a different solver or code base, and which only repeated MechForge's own assumptions |

Failures, no-candidate outcomes and unsupported cases are reported with the same weight as successes.

## 5. Limits of any result

A pass under this protocol means that the supported part of a requirement produced a candidate that
passed the declared checks. It does not mean the design is fit to build, certified or safe.
Physical testing and review by a qualified engineer remain necessary before manufacture or use.

## 6. Open

- Source selection: none chosen. MechForge's maintainers or an outside party should propose sources,
  because the agent that writes MechForge code should not also choose the cases it is judged on.
  2026-12-13: the intake layout exists (`benchmarks/SELECTION_REQUEST.md`) and states what a
  proposal must contain; the selection itself remains open and is not the code agent's to make.
- Storage layout `benchmarks/`: created 2026-12-13 as the intake described above; no source
  recorded yet.
