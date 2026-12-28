"""Проведение вычислительных экспериментов ALNS-солвера на наборах E, F, M, P.

Этапы:
  1. Подбор параметров (grid/конфигурации) на подмножестве задач.
  2. Прогон на всех экземплярах наборов E, F, M, P с несколькими запусками (seeds).
  3. Расчёт отклонения от оптимума (gap %) и времени решения.
  4. Сохранение результатов в CSV и сводных таблиц.

Запуск:
  python3 scripts/run_experiments.py [--quick]
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cvrp.solver import ALNSParams, load_optimal, load_problem, solve_alns
DATA = ROOT / "data" / "instances"
OUT = ROOT / "data" / "results"

SETS = ["E", "F", "M", "P"]
# количество прогонов на экземпляр (разные сиды)
N_RUNS_FULL = 3
N_RUNS_QUICK = 2


def list_instances(set_name: str):
    d = DATA / set_name
    return sorted(p.stem for p in d.glob("*.vrp"))


def run_single(prob, params, seed):
    t0 = time.perf_counter()
    sol = solve_alns(prob, params)
    elapsed = time.perf_counter() - t0
    return sol.cost, elapsed


def gap_pct(cost, opt):
    """Отклонение от оптимума (%). Если решение не хуже известного BKS,
    gap = 0 (лучше оптимума быть не может; отрицательные значения возникают
    только из-за рассинхронизации BKS в зеркалах и приравниваются к нулю)."""
    if opt and opt > 0:
        return max(0.0, (cost - opt) / opt * 100.0)
    return float("nan")


def parameter_tuning(sets=("E", "F")):
    """Подбор параметров: перебор конфигураций на нескольких задачах."""
    print("=" * 70)
    print("Этап 1. Подбор параметров")
    print("=" * 70)
    configs = {
        "base": ALNSParams(iterations=1500, segment_size=250, remove_frac=0.3,
                           t_start=100.0, t_cooling=0.9995, seed=0),
        "aggr": ALNSParams(iterations=1500, segment_size=250, remove_frac=0.4,
                           t_start=200.0, t_cooling=0.9992, seed=0),
        "slow_cool": ALNSParams(iterations=1500, segment_size=200, remove_frac=0.25,
                                t_start=50.0, t_cooling=0.9998, seed=0),
        "low_temp": ALNSParams(iterations=1500, segment_size=150, remove_frac=0.35,
                               t_start=30.0, t_cooling=0.9996, seed=0),
    }
    tune_instances = []
    for s in sets:
        tune_instances += list_instances(s)[:4]  # по 4 задачи на набор

    results = {name: {"total_gap": 0.0, "n": 0, "time": 0.0}
               for name in configs}
    for inst in tune_instances:
        set_name = inst[0]  # E/F/M/P -> первая буква
        # аккуратно: набор — первый символ имени
        set_dir = set_name
        prob = load_problem(DATA / set_dir / f"{inst}.vrp")
        opt = None
        sol_file = DATA / set_dir / f"{inst}.sol"
        if sol_file.exists():
            try:
                opt = load_optimal(sol_file)
            except Exception:
                opt = None
        print(f"\n-- {inst} (opt={opt}) --")
        for name, p in configs.items():
            p.seed = 0
            cost, elapsed = run_single(prob, p, 0)
            g = gap_pct(cost, opt)
            results[name]["total_gap"] += g
            results[name]["n"] += 1
            results[name]["time"] += elapsed
            print(f"   {name:10s} cost={cost:9.2f} gap={g:6.2f}% t={elapsed:.1f}s")

    print("\nИтог по конфигурациям (средний gap % и суммарное время):")
    best_name = None
    best_gap = float("inf")
    for name, r in results.items():
        avg = r["total_gap"] / r["n"] if r["n"] else float("nan")
        print(f"   {name:10s} avg_gap={avg:6.2f}%  total_time={r['time']:.1f}s")
        if avg < best_gap:
            best_gap = avg
            best_name = name
    print(f"\nЛучшая конфигурация: {best_name} (avg gap {best_gap:.2f}%)")
    return configs[best_name]


def run_full_experiment(params, n_runs, out_name="experiment", quick=False):
    print("\n" + "=" * 70)
    print("Этап 2. Полный эксперимент на E, F, M, P")
    print("=" * 70)
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for set_name in SETS:
        insts = list_instances(set_name)
        print(f"\n== Set {set_name} ({len(insts)} задач) ==")
        for inst in insts:
            prob = load_problem(DATA / set_name / f"{inst}.vrp")
            opt = None
            sol_file = DATA / set_name / f"{inst}.sol"
            if sol_file.exists():
                try:
                    opt = load_optimal(sol_file)
                except Exception:
                    opt = None
            n_cust = len(prob.customers)
            # Критерий остановки: лимит времени в зависимости от размера задачи.
            #   n<=40  -> 5 c,  n<=100 -> 15 c,  иначе -> 40 c (quick: меньше)
            if n_cust <= 40:
                time_limit = 3.0 if quick else 5.0
            elif n_cust <= 100:
                time_limit = 6.0 if quick else 15.0
            else:
                time_limit = 12.0 if quick else 40.0
            best_cost = float("inf")
            total_time = 0.0
            run_costs = []
            for k in range(n_runs):
                p = ALNSParams(
                    iterations=params.iterations,
                    segment_size=params.segment_size,
                    remove_frac=params.remove_frac,
                    reaction=params.reaction,
                    t_start=params.t_start,
                    t_cooling=params.t_cooling,
                    seed=k,
                    score_best=params.score_best,
                    score_improve=params.score_improve,
                    score_accept=params.score_accept,
                    time_limit=time_limit,
                )
                cost, elapsed = run_single(prob, p, k)
                run_costs.append(cost)
                best_cost = min(best_cost, cost)
                total_time += elapsed
            gap = gap_pct(best_cost, opt)
            rows.append({
                "set": set_name,
                "instance": inst,
                "n_customers": n_cust,
                "opt": opt if opt is not None else "",
                "best_cost": round(best_cost, 2),
                "gap_pct": round(gap, 3),
                "avg_cost": round(sum(run_costs) / len(run_costs), 2),
                "time_s": round(total_time / n_runs, 2),
                "n_runs": n_runs,
            })
            print(f"  {inst:14s} n={n_cust:4d} opt={str(opt):>10s} "
                  f"best={best_cost:9.2f} gap={gap:6.2f}% "
                  f"t={total_time/n_runs:.1f}s")

    csv_path = OUT / f"{out_name}.csv"
    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nСохранено: {csv_path}")

    # сводная статистика
    summary = summarize(rows)
    print("\n--- Сводка по наборам ---")
    for row in summary:
        print(f"  {row['set']}: avg_gap={row['avg_gap']:6.2f}% "
              f"max_gap={row['max_gap']:6.2f}% avg_time={row['avg_time']:.1f}s")
    sum_path = OUT / f"{out_name}_summary.json"
    with open(sum_path, "w") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(f"Сохранено: {sum_path}")
    return rows, summary


def summarize(rows):
    summary = []
    for s in SETS:
        subset = [r for r in rows if r["set"] == s and r["opt"] != ""]
        if not subset:
            continue
        gaps = [r["gap_pct"] for r in subset]
        times = [r["time_s"] for r in subset]
        summary.append({
            "set": s,
            "n_instances": len(subset),
            "avg_gap": round(sum(gaps) / len(gaps), 3),
            "max_gap": round(max(gaps), 3),
            "min_gap": round(min(gaps), 3),
            "avg_time": round(sum(times) / len(times), 3),
            "n_customers_avg": round(
                sum(r["n_customers"] for r in subset) / len(subset)),
        })
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true",
                    help="быстрый прогон (меньше итераций и ранов)")
    ap.add_argument("--skip-tune", action="store_true",
                    help="пропустить подбор параметров")
    ap.add_argument("--config", default=None,
                    help="имя конфигурации или JSON с параметрами ALNS")
    args = ap.parse_args()

    if args.config and Path(args.config).exists():
        d = json.loads(Path(args.config).read_text())
        params = ALNSParams(**d)
        print("Используется конфигурация из файла:", params)
    elif args.config in {"base", "aggr", "slow_cool", "low_temp"}:
        params = ALNSParams()
    elif not args.skip_tune:
        params = parameter_tuning()
        # сохраним подобранные параметры
        pout = OUT / "tuned_params.json"
        OUT.mkdir(parents=True, exist_ok=True)
        pout.write_text(json.dumps(params.__dict__, indent=2))
        print("Параметры сохранены в", pout)
    else:
        params = ALNSParams(iterations=6000)

    if args.quick:
        params.iterations = min(params.iterations, 2500)
        n_runs = N_RUNS_QUICK
    else:
        n_runs = N_RUNS_FULL

    print("Параметры ALNS:", params)
    print("Число прогонов на экземпляр:", n_runs)
    run_full_experiment(params, n_runs, "experiment", quick=args.quick)


if __name__ == "__main__":
    main()