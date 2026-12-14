# Benchmark source selection request (E026)

The protocol freezes the rules in [docs/BENCHMARK_PROTOCOL.md](../docs/BENCHMARK_PROTOCOL.md)
but deliberately leaves the choice open: "MechForge's maintainers or an outside party should
propose sources, because the agent that writes MechForge code should not also choose the
cases it is judged on." This folder is the intake for that decision.

## What to provide, per source

For each of the five requirements, name the source and record, in
`benchmarks/<id>/SOURCE.md`, following the protocol:

1. Full citation or link, author, date and version.
2. The licence, and whether the text may be copied into the repository. If not, store a
   summary and the link only; the summary must not paraphrase away a requirement.
3. The scope of the requirement, as written.
4. The data the source does not give (loads, duty, materials, tolerances, environment),
   listed as missing and never filled silently.
5. Acceptance criteria as the source states them, plus any criterion MechForge adds, marked
   as added.

## What the agent will do once sources are named

- Record each source and mark it development or held-out at that moment (at least three
  held-out, per protocol section 2).
- Encode held-out requirements into MechForge's request format and commit the encoding
  before the first held-out run.
- Run each case once against the committed code, and keep every failure in the record.

## Candidate domains, as orientation only

Reducer, reciprocating machine, manipulator, pump, handling or sorting machine. Acceptable
source kinds: published design exercises, textbook design problems, standards examples,
public competition briefs, or requirements written by a third party for this purpose. A
source is rejected, with the reason recorded, when its requirements are too incomplete to
judge a result, or when its licence forbids the use.

The agent must not select, edit, soften or complete a requirement. Anything found missing is
declared missing and blocks only the evaluations that depend on it.

## Protocol v1 runner

After the owner or independent evaluator registers a source, commit `SOURCE.md`, `request.json`
and `criteria.json` in the case directory. The current runner accepts the
[`requirements_to_machine` contract](../docs/REQUIREMENTS_TO_MACHINE.md). List other parts explicitly
as unsupported in the criteria so the coverage denominator includes them.

`criteria.json` contains `protocol_version: 1`, `split` (`development` or `held_out`),
`architecture`, `selected_by`, `human_interventions` and a `criteria` array. Each criterion has
an `id`, a boolean `hard` and one of these definitions.

| Kind | Fields |
|---|---|
| `metric` | `case`, `metric`, and `bounds` with `min` and/or `max` in the metric's declared units. Use `output` for a named functional port in the typed family |
| `stage` | `stage` matching a stage ID in the versioned run |
| `unsupported`, `insufficient_data` | `reason` with the missing capability or source information |

```text
python -m mechforge.benchmark run benchmarks/<id>
python -m mechforge.benchmark compare benchmarks/<id1> benchmarks/<id2> benchmarks/<id3> benchmarks/<id4> benchmarks/<id5>
```

The runner requires committed inputs and engine code. It reserves one attempt per case, records
source and request hashes, verifies the package, and retains run artifacts, status, coverage,
violations, candidate rejections, declared human interventions and wall time. Process-tree peak
memory is currently uninstrumented and recorded as missing. The comparison checks the number of
distinct architectures and the held-out split. The owner or evaluator attests source independence.
