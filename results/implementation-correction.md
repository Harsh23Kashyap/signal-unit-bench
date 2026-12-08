# Implementation correction

2026-12-08T02:19:12.875492+00:00

First run used algebraically equivalent gamma*(U-L) in the threshold rise. The pinned Graphene source uses U-convex and multiplies the exponential ratio; these differ at floating boundaries. Correct the implementation to the source operation order without changing the frozen cohort, methods or endpoints. Preserve first-run-study.json and first-run.txt. Source exp uses NumPy, local reimplementation uses math; separately probe source and retain exact binary discrepancies. No parameter or outcome-driven selection.
