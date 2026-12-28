"""Построение графиков зависимости качества/скорости от размерности и типа задачи.

Читает data/results/experiment.csv и строит:
  - gap vs n (число клиентов), по цветам наборов
  - средний gap и время по наборам (bar chart)
  - gap по наборам (box plot)
Сохраняет PNG в data/results/figures/.
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CSV = ROOT / "data" / "results" / "experiment.csv"
FIG = ROOT / "data" / "results" / "figures"


def main():
    if not CSV.exists():
        print(f"Не найден {CSV}; сначала запустите run_experiments.py")
        return
    df = pd.read_csv(CSV)
    FIG.mkdir(parents=True, exist_ok=True)

    # 1) gap vs n_customers по наборам
    fig, ax = plt.subplots(figsize=(9, 6))
    colors = {"E": "tab:blue", "F": "tab:orange", "M": "tab:green", "P": "tab:red"}
    for s in ["E", "F", "M", "P"]:
        sub = df[df["set"] == s]
        ax.scatter(sub["n_customers"], sub["gap_pct"], label=s,
                   color=colors.get(s), alpha=0.8, s=60)
    ax.axhline(10, color="gray", ls="--", lw=1, label="порог 10%")
    ax.set_xlabel("Число клиентов (n)")
    ax.set_ylabel("Отклонение от оптимума, gap %")
    ax.set_title("Качество решения vs размерность задачи (по наборам)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG / "gap_vs_n.png", dpi=150)
    plt.close(fig)

    # 2) средний gap и время по наборам (два подграфика)
    sets = ["E", "F", "M", "P"]
    avg_gap = [df[df["set"] == s]["gap_pct"].mean() for s in sets]
    avg_time = [df[df["set"] == s]["time_s"].mean() for s in sets]

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    axes[0].bar(sets, avg_gap, color=[colors[s] for s in sets])
    axes[0].set_ylabel("Средний gap %")
    axes[0].set_title("Средний gap по наборам")
    axes[0].grid(axis="y", alpha=0.3)
    for i, v in enumerate(avg_gap):
        axes[0].text(i, v + 0.1, f"{v:.2f}", ha="center")

    axes[1].bar(sets, avg_time, color=[colors[s] for s in sets])
    axes[1].set_ylabel("Среднее время, с")
    axes[1].set_title("Среднее время по наборам")
    axes[1].grid(axis="y", alpha=0.3)
    for i, v in enumerate(avg_time):
        axes[1].text(i, v + 0.1, f"{v:.2f}", ha="center")

    fig.tight_layout()
    fig.savefig(FIG / "summary_by_set.png", dpi=150)
    plt.close(fig)

    # 3) box plot gap по наборам
    fig, ax = plt.subplots(figsize=(8, 5))
    data = [df[df["set"] == s]["gap_pct"].dropna().values for s in sets]
    ax.boxplot(data, tick_labels=sets)
    ax.set_ylabel("gap %")
    ax.set_title("Распределение gap по наборам")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG / "gap_boxplot.png", dpi=150)
    plt.close(fig)

    # 4) gap по диапазонам размерности
    def bucket(n):
        if n <= 40:
            return "n<=40"
        if n <= 100:
            return "40<n<=100"
        return "n>100"

    df["size_bucket"] = df["n_customers"].apply(bucket)
    order = ["n<=40", "40<n<=100", "n>100"]
    fig, ax = plt.subplots(figsize=(8, 5))
    data = [df[df["size_bucket"] == b]["gap_pct"].dropna().values for b in order]
    ax.boxplot(data, tick_labels=order)
    ax.set_ylabel("gap %")
    ax.set_xlabel("Диапазон размерности")
    ax.set_title("Зависимость gap от размерности задачи")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG / "gap_by_size.png", dpi=150)
    plt.close(fig)

    print(f"Графики сохранены в {FIG}")


if __name__ == "__main__":
    main()