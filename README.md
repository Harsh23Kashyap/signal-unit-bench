# Signal Unit Bench

An independent research companion to SPADE (OSDI2026), by Adam Lechowicz, Rohan Shenoy, Noman Bashir, Mohammad Hajiesmaili, Adam Wierman and Christina Delimitrou.

The same physical signal, expressed in grams, kilograms or milligrams, gives different conditional executor counts in 135of576 frozen authored records. Effective allocations after admission differ in99 records. A declared reference-unit wrapper preserves the original gram policy across all576 records. Range-gap normalization is consistent too, but changes108 gram-unit decisions. Fixed allocation is a simple consistency control, not a good-performance claim.

Case61: signal75gCO2e/kWh, bounds50–150, gamma.5, initial25 executors, relative importance.25. Raw count13 in grams,19 in kilograms,12 in milligrams. The app opens this actual saved case, compares allfourpolicies, provides local browser arithmetic, and exports full evidence JSON or filtered receipt CSV.

These are decision-kernel tests, not workload, model, Spark, cluster, carbon or completion-time measurements. The576 records include468 distinct numeric states: constant-range position labels repeat inputs. No population estimate or confidence interval. The source paper and implementation have different parallelism expressions; this study audits the pinned Graphene source rule, not a claimed full reproduction.

## Reproduce

Python3.12 or later; standard library only for the primary study/checks/build:

```sh
python3 research/check_study.py
python3 research/check_controls.py
python3 build.py
python3 -m http.server 8000 --directory website
```

Open http://localhost:8000. The page checks its fetched payload SHA256 before displaying evidence. No external fonts, models, scripts or data are fetched. To produce a new output without changing the saved result:

```sh
python3 research/run_study.py /tmp/signal-unit-replay.json
```

Compare that file byte-for-byte with results/study.json. Existing target files are refused. Inputs/protocol/source retain their sealed hashes. The offline checker independently arranges arithmetic using60-digit Decimal, with binary64exp-underflow semantics explicitly retained. Seven known answers, six planted corruptions,1728 unit invariances, reversed receipt order and byte-identical replay passed locally. The optional source probe requires NumPy2.4.4; it executes only reviewed AST fragments, not upstream imports or a full agent:

```sh
python3 research/probe_upstream.py
```

See FINDINGS.md, SOURCES.md, study/PROTOCOL.md, study/seal.json, results/, QA.md and NOTICE.md for limitations, reading coverage, corrections and attribution. First execution and failed validation evidence are preserved. No endorsement, MS advising opening or funding is inferred from this project.
