# FleetOpt Solver Benchmarks

Run the reproducible multi-solver benchmark CLI:

```bash
python benchmarks/bench_solvers.py
```

This evaluates `greedy_baseline`, `ortools_mip`, and `ortools_vrp_gls` across
synthetic 15-hub, 30-hub, and 50-hub India-corridor instances under identical
time budgets, writes `benchmarks/latest_results.json`, and prints a Markdown
comparison table.
