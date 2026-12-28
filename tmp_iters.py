import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cvrp.solver import load_problem, load_optimal, solve_alns, ALNSParams

cases = [
    ("E/E-n22-k4", 5),    # n<=40
    ("P/P-n55-k8", 15),   # n<=100
    ("E/E-n101-k14", 15), # n<=100
    ("M/M-n151-k12", 40), # n>100
    ("M/M-n200-k17", 40), # n>100
]
for c, tl in cases:
    p = load_problem(f"data/instances/{c}.vrp")
    opt = load_optimal(f"data/instances/{c}.sol")
    sol = solve_alns(p, ALNSParams(iterations=1_000_000, time_limit=tl, seed=0))
    gap = max(0.0, (sol.cost - opt) / opt * 100)
    print(f"{c:16s} n={len(p.customers):3d} time_limit={tl}s -> "
          f"iterations={sol.iterations_done:7d} cost={sol.cost} gap={gap:.2f}%")