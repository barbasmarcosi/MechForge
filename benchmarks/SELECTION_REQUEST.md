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
