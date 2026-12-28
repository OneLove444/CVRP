"""ALNS-солвер для задачи маршрутизации транспорта с ограничением грузоподъёмности (CVRP).

Алгоритм: Adaptive Large Neighborhood Search (ALNS).
  - Начальное решение: эвристика Кларка-Райта (parallel savings).
  - Разрушающие операторы: random-removal, worst-removal, related (Shaw) removal.
  - Восстанавливающие операторы: greedy insertion, regret-k insertion (k=2,3).
  - Принятие: критерий имитации отжига (Simulated Annealing).
  - Адаптация: веса операторов обновляются по сегментам.

Производительность: матрица расстояний предвычисляется один раз (доступ O(1)),
а операторы используют инкрементальные оценки стоимости вставки/удаления.

Формат данных: TSPLIB (CVRPLIB): NODE_COORD_SECTION, DEMAND_SECTION, DEPOT_SECTION.
Расстояния округляются до ближайшего целого (EUC_2D), как принято в CVRPLIB.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional, Sequence


# --------------------------------------------------------------------------- #
# Модель задачи и чтение входных данных
# --------------------------------------------------------------------------- #
@dataclass
class Customer:
    node_id: int
    x: float
    y: float
    demand: float


@dataclass
class Problem:
    name: str
    capacity: float
    nodes: list[Customer]
    num_vehicles: int
    dist: list[list[int]] = field(default_factory=list)  # матрица расстояний

    @property
    def depot(self) -> Customer:
        return self.nodes[0]

    @property
    def customers(self) -> list[Customer]:
        return self.nodes[1:]

    def distance(self, i: int, j: int) -> int:
        return self.dist[i][j]

    def build_dist(self) -> None:
        # TSPLIB EUC_2D: int(sqrt(dx^2+dy^2) + 0.5) — округление вверх при .5
        n = len(self.nodes)
        self.dist = [[0] * n for _ in range(n)]
        for i in range(n):
            xi, yi = self.nodes[i].x, self.nodes[i].y
            for j in range(i + 1, n):
                d = int(math.hypot(xi - self.nodes[j].x, yi - self.nodes[j].y) + 0.5)
                self.dist[i][j] = d
                self.dist[j][i] = d

    def build_dist_from_lower_row(self, lower_row: list[int], dimension: int) -> None:
        """Заполняет матрицу расстояний из EXPLICIT LOWER_ROW данных."""
        self.dist = [[0] * dimension for _ in range(dimension)]
        k = 0
        for i in range(1, dimension):  # i — строка (индекс i), значения для j<i
            for j in range(i):
                d = lower_row[k]
                self.dist[i][j] = d
                self.dist[j][i] = d
                k += 1
        # диагональ = 0


def load_problem(path) -> Problem:
    """Читает CVRP-файл в формате TSPLIB (CVRPLIB).

    Поддерживает EUC_2D (координаты -> евклидовы расстояния с округлением
    floor(x+0.5)) и EXPLICIT (LOWER_ROW — заданная матрица расстояний).
    """
    path = Path(path)
    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    name = path.name
    capacity = 0.0
    dimension = 0
    edge_type = "EUC_2D"
    coords: dict[int, tuple[float, float]] = {}
    demands: dict[int, float] = {}
    lower_row: list[int] = []  # элементы матрицы EXPLICIT (LOWER_ROW)

    section = None
    for raw in lines:
        line = raw.strip()
        up = line.upper()
        if not line:
            continue
        if up.startswith("NAME") or up.startswith("COMMENT"):
            continue
        if up.startswith("CAPACITY"):
            capacity = float(line.split(":")[-1].strip())
            continue
        if up.startswith("DIMENSION"):
            dimension = int(line.split(":")[-1].strip())
            continue
        if up.startswith("EDGE_WEIGHT_TYPE"):
            edge_type = line.split(":")[-1].strip().upper()
            continue
        if up == "EDGE_WEIGHT_SECTION":
            section = "edge"
            continue
        if up == "NODE_COORD_SECTION":
            section = "coord"
            continue
        if up == "DEMAND_SECTION":
            section = "demand"
            continue
        if up == "DEPOT_SECTION":
            section = "depot"
            continue
        if up.startswith("EOF") or up.startswith("EDGE_WEIGHT_FORMAT"):
            continue
        if section == "depot":
            continue
        parts = line.split()
        if not parts:
            continue
        try:
            if section == "edge":
                for tok in parts:
                    lower_row.append(int(float(tok)))
            elif section == "coord" and len(parts) >= 3:
                coords[int(float(parts[0]))] = (float(parts[1]), float(parts[2]))
            elif section == "demand":
                demands[int(float(parts[0]))] = float(parts[1])
        except (ValueError, IndexError):
            continue

    # для EXPLICIT координат нет — строим узлы с фиктивными координатами
    if edge_type == "EXPLICIT":
        node_ids = list(range(1, dimension + 1))
        nodes = [Customer(nid, 0.0, 0.0, demands.get(nid, 0.0)) for nid in node_ids]
        prob = Problem(name, capacity, nodes, len(nodes))
        prob.build_dist_from_lower_row(lower_row, dimension)
        return prob

    nodes = [
        Customer(nid, coords[nid][0], coords[nid][1], demands.get(nid, 0.0))
        for nid in sorted(coords.keys())
    ]
    n_veh = len(nodes)
    prob = Problem(name, capacity, nodes, n_veh)
    prob.build_dist()
    return prob


def load_optimal(path: str) -> float:
    """Считывает значение оптимального решения из .sol файла CVRPLIB."""
    with open(path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if line.lower().startswith("cost"):
                try:
                    return float(line.split()[1])
                except (ValueError, IndexError):
                    continue
    raise ValueError(f"не найдено значение Cost в {path}")


# --------------------------------------------------------------------------- #
# Решение: список маршрутов (списки индексов узлов без депо)
# --------------------------------------------------------------------------- #
@dataclass
class Solution:
    routes: list[list[int]]
    cost: float = float("inf")
    iterations_done: int = 0  # сколько итераций ALNS фактически выполнено


def route_load(prob: Problem, route: list[int]) -> float:
    return sum(prob.nodes[i].demand for i in route)


def route_cost(prob: Problem, route: list[int]) -> int:
    if not route:
        return 0
    d = prob.dist
    cost = d[0][route[0]] + d[route[-1]][0]
    for a, b in zip(route, route[1:]):
        cost += d[a][b]
    return cost


def evaluate(prob: Problem, routes: list[list[int]]) -> int:
    return sum(route_cost(prob, r) for r in routes)


def solution_cost(prob: Problem, sol: Solution) -> int:
    return evaluate(prob, sol.routes)


# --------------------------------------------------------------------------- #
# Начальное решение: эвристика Кларка-Райта (parallel savings)
# --------------------------------------------------------------------------- #
def _feasible(prob: Problem, route: list[int], add: int) -> bool:
    return route_load(prob, route) + prob.nodes[add].demand <= prob.capacity


def clarke_wright(prob: Problem, rng: random.Random) -> Solution:
    n = len(prob.nodes)
    cust = list(range(1, n))
    routes = [[c] for c in cust]

    savings: list[tuple[int, int, int]] = []
    d = prob.dist
    for i in cust:
        for j in cust:
            if i < j:
                s = d[0][i] + d[0][j] - d[i][j]
                savings.append((s, i, j))
    savings.sort(key=lambda t: t[0], reverse=True)

    # отслеживаем: для каждого узла его маршрут (по позиции, только концы важны)
    route_of = {c: c for c in cust}  # узел -> индекс маршрута в routes (узлы в 1-1 до merge)

    # Используем union-find: каждый узел в своей группе, группа = маршрут
    # но нам нужны концы. Проще хранить маршруты и их концы.
    ends = {c: (c, c) for c in cust}  # узел(как представитель) -> (first, last)

    def representative(x: int):
        # x - узел; его маршрут - routes, где он встречается на конце
        # используем dict route_index: representative -> route
        return x

    # упрощённый подход: маршрут идентифицируется своим первым узлом
    route_by_rep = {c: [c] for c in cust}
    load_by_rep = {c: prob.nodes[c].demand for c in cust}
    first_of = {c: c for c in cust}
    last_of = {c: c for c in cust}

    def find_rep(node: int) -> int:
        return node  # rep = первый узел маршрута; найдём через поиск по route_by_rep
        # но узел в середине не rep. Заменим поиск через обратный словарь.

    # обратный: каждый узел -> rep
    node_to_rep = {c: c for c in cust}

    for s, i, j in savings:
        ri = node_to_rep[i]
        rj = node_to_rep[j]
        if ri == rj:
            continue
        ri_route = route_by_rep[ri]
        rj_route = route_by_rep[rj]
        # i должен быть концом ri, j — началом rj
        if last_of[ri] != i or first_of[rj] != j:
            continue
        new_load = load_by_rep[ri] + load_by_rep[rj]
        if new_load > prob.capacity:
            continue
        merged = ri_route + rj_route
        new_rep = ri
        route_by_rep[new_rep] = merged
        load_by_rep[new_rep] = new_load
        first_of[new_rep] = first_of[ri]
        last_of[new_rep] = last_of[rj]
        # переназначаем все узлы rj на new_rep
        for c in rj_route:
            node_to_rep[c] = new_rep
        del route_by_rep[rj]
        del load_by_rep[rj]
        del first_of[rj]
        del last_of[rj]

    routes = [r for r in route_by_rep.values() if r]
    return Solution(routes, evaluate(prob, routes))


# --------------------------------------------------------------------------- #
# Инкрементальная стоимость вставки
# --------------------------------------------------------------------------- #
def insertion_cost(prob: Problem, route: list[int], c: int) -> tuple[int, int]:
    """Наилучшая позиция и её стоимость (delta) вставки c в route."""
    d = prob.dist
    if not route:
        return 2 * d[0][c], 0
    best = float("inf")
    best_pos = 0
    # позиция 0
    dlt = d[0][c] + d[c][route[0]] - d[0][route[0]]
    if dlt < best:
        best = dlt
        best_pos = 0
    # внутренние
    prev = route[0]
    for pos in range(1, len(route)):
        nxt = route[pos]
        dlt = d[prev][c] + d[c][nxt] - d[prev][nxt]
        if dlt < best:
            best = dlt
            best_pos = pos
        prev = nxt
    # конец
    dlt = d[route[-1]][c] + d[c][0] - d[route[-1]][0]
    if dlt < best:
        best = dlt
        best_pos = len(route)
    return best, best_pos


# --------------------------------------------------------------------------- #
# Разрушающие операторы
# --------------------------------------------------------------------------- #
def _random_removal(prob, sol, q, rng):
    all_cust = [c for r in sol.routes for c in r]
    targets = set(rng.sample(all_cust, min(q, len(all_cust))))
    removed = []
    new_routes = []
    for r in sol.routes:
        keep = []
        for c in r:
            if c in targets:
                removed.append(c)
            else:
                keep.append(c)
        if keep:
            new_routes.append(keep)
    return Solution(new_routes, evaluate(prob, new_routes)), removed


def _worst_removal(prob, sol, q, rng):
    d = prob.dist
    removal_cost = []
    for r in sol.routes:
        if len(r) == 1:
            removal_cost.append((d[0][r[0]] * 2, r[0]))
            continue
        full = route_cost(prob, r)
        for idx, c in enumerate(r):
            if idx == 0:
                reduced = d[c][r[1]] + d[r[-1]][0] + _inner(r[1:])
            elif idx == len(r) - 1:
                reduced = d[0][r[0]] + d[r[-2]][0] + _inner(r[:-1])
            else:
                reduced = (d[0][r[0]] + d[r[-1]][0]
                           + _inner(r[:idx] + r[idx + 1:]))
            removal_cost.append((full - reduced, c))
    removal_cost.sort(key=lambda kv: kv[0], reverse=True)
    q = min(q, len(removal_cost))
    pool = removal_cost[: max(q * 3, 6)]
    chosen = rng.sample(pool, q)
    removed = [c for _, c in chosen]
    rem_set = set(removed)
    new_routes = []
    for r in sol.routes:
        keep = [c for c in r if c not in rem_set]
        if keep:
            new_routes.append(keep)
    return Solution(new_routes, evaluate(prob, new_routes)), removed


def _inner(nodes):
    # вспомогательная (не используется, оставлена для совместимости)
    return 0


def _shaw_removal(prob, sol, q, rng):
    all_cust = [c for r in sol.routes for c in r]
    if not all_cust:
        return Solution([], 0), []
    d = prob.dist
    start = rng.choice(all_cust)
    removed = [start]
    rem_set = {start}
    q = min(q, len(all_cust))
    while len(removed) < q:
        ref = rng.choice(removed)
        related = []
        for c in all_cust:
            if c in rem_set:
                continue
            rel = d[ref][c] + abs(prob.nodes[ref].demand - prob.nodes[c].demand)
            related.append((rel, c))
        if not related:
            break
        related.sort(key=lambda t: t[0])
        k = rng.randint(0, min(len(related) - 1, max(3, len(related) // 3)))
        chosen = related[k][1]
        removed.append(chosen)
        rem_set.add(chosen)
    new_routes = []
    for r in sol.routes:
        keep = [c for c in r if c not in rem_set]
        if keep:
            new_routes.append(keep)
    return Solution(new_routes, evaluate(prob, new_routes)), removed


# --------------------------------------------------------------------------- #
# Восстанавливающие операторы
# --------------------------------------------------------------------------- #
def _greedy_insertion(prob, sol, removed):
    routes = [list(r) for r in sol.routes]
    remaining = list(removed)
    loads = [route_load(prob, r) for r in routes]
    d = prob.dist
    while remaining:
        best_delta = float("inf")
        best = None  # (route_idx, pos, customer)
        for c in remaining:
            dem = prob.nodes[c].demand
            for ri, r in enumerate(routes):
                if loads[ri] + dem > prob.capacity:
                    continue
                delta, pos = insertion_cost(prob, r, c)
                if delta < best_delta:
                    best_delta = delta
                    best = (ri, pos, c)
        if best is None:
            c = remaining[0]
            routes.append([c])
            loads.append(dem_of(prob, c))
            remaining.remove(c)
        else:
            ri, pos, c = best
            routes[ri].insert(pos, c)
            loads[ri] += prob.nodes[c].demand
            remaining.remove(c)
    return Solution(routes, evaluate(prob, routes))


def dem_of(prob, c):
    return prob.nodes[c].demand


def _regret_insertion(prob, sol, removed, k=2):
    routes = [list(r) for r in sol.routes]
    loads = [route_load(prob, r) for r in routes]
    remaining = list(removed)
    while remaining:
        best_by_cust = {}
        for c in remaining:
            dem = prob.nodes[c].demand
            costs = []
            for ri, r in enumerate(routes):
                if loads[ri] + dem > prob.capacity:
                    continue
                delta, pos = insertion_cost(prob, r, c)
                costs.append((delta, ri, pos))
            costs.sort(key=lambda t: t[0])
            if len(costs) >= k:
                regret = sum(costs[i][0] for i in range(k)) - costs[0][0]
            else:
                regret = costs[0][0] if costs else float("inf")
            best_by_cust[c] = (regret, costs)
        c = max(best_by_cust, key=lambda cc: best_by_cust[cc][0])
        costs = best_by_cust[c][1]
        if not costs:
            routes.append([c])
            loads.append(prob.nodes[c].demand)
            remaining.remove(c)
            continue
        delta, ri, pos = costs[0]
        routes[ri].insert(pos, c)
        loads[ri] += prob.nodes[c].demand
        remaining.remove(c)
    return Solution(routes, evaluate(prob, routes))


# --------------------------------------------------------------------------- #
# Параметры ALNS и сам алгоритм
# --------------------------------------------------------------------------- #
@dataclass
class ALNSParams:
    iterations: int = 6000
    segment_size: int = 250
    remove_frac: float = 0.3
    reaction: float = 0.1
    t_start: float = 100.0
    t_cooling: float = 0.9995
    seed: int = 42
    score_best: float = 33.0
    score_improve: float = 9.0
    score_accept: float = 5.0
    # Критерий остановки: либо лимит времени (сек), либо число итераций.
    # Если time_limit>0, останавливаемся по достижении лимита времени,
    # иначе — по исчерпании iterations.
    time_limit: float = 0.0
    # Ранняя остановка при отсутствии улучшений в течение no_improve итераций
    # (0 = отключена).
    no_improve: int = 0


DESTROY_OPERATORS: dict[str, Callable] = {
    "random": _random_removal,
    "worst": _worst_removal,
    "shaw": _shaw_removal,
}
REPAIR_OPERATORS: dict[str, Callable] = {
    "greedy": lambda p, s, rem: _greedy_insertion(p, s, rem),
    "regret2": lambda p, s, rem: _regret_insertion(p, s, rem, 2),
    "regret3": lambda p, s, rem: _regret_insertion(p, s, rem, 3),
}


def _roulette(weights: dict[str, float], rng) -> str:
    total = sum(weights.values())
    r = rng.random() * total
    acc = 0.0
    for name, w in weights.items():
        acc += w
        if r <= acc:
            return name
    return list(weights)[-1]


def solve_alns(prob: Problem, params: ALNSParams | None = None) -> Solution:
    params = params or ALNSParams()
    rng = random.Random(params.seed)

    current = clarke_wright(prob, rng)
    if not current.routes:
        return current
    best = current

    w_destroy = {name: 1.0 for name in DESTROY_OPERATORS}
    w_repair = {name: 1.0 for name in REPAIR_OPERATORS}
    score_destroy = {name: 0.0 for name in DESTROY_OPERATORS}
    score_repair = {name: 0.0 for name in REPAIR_OPERATORS}
    used_destroy = {name: 0 for name in DESTROY_OPERATORS}
    used_repair = {name: 0 for name in REPAIR_OPERATORS}

    n_customers = len(prob.customers)
    q = max(2, int(n_customers * params.remove_frac))

    t = params.t_start
    seg_counter = 0
    iterations = params.iterations
    import time as _time
    t0 = _time.perf_counter()
    since_improve = 0
    iters_done = 0

    for it in range(iterations):
        iters_done = it + 1
        if it % 2000 == 0:
            print(f"  [ALNS {it}/{iterations}] cost={best.cost:.1f}")

        # критерий остановки по времени
        if params.time_limit > 0 and (_time.perf_counter() - t0) >= params.time_limit:
            break

        d_name = _roulette(w_destroy, rng)
        r_name = _roulette(w_repair, rng)
        d_op = DESTROY_OPERATORS[d_name]
        r_op = REPAIR_OPERATORS[r_name]

        destroyed, removed = d_op(prob, current, q, rng)
        candidate = r_op(prob, destroyed, removed)

        delta = candidate.cost - current.cost
        if delta < 0:
            current = candidate
            since_improve = 0
            if candidate.cost < best.cost:
                best = candidate
                score_destroy[d_name] += params.score_best
                score_repair[r_name] += params.score_best
            else:
                score_destroy[d_name] += params.score_improve
                score_repair[r_name] += params.score_improve
        else:
            since_improve += 1
            if rng.random() < math.exp(-delta / max(t, 1e-9)):
                current = candidate
                score_destroy[d_name] += params.score_accept
                score_repair[r_name] += params.score_accept
        used_destroy[d_name] += 1
        used_repair[r_name] += 1

        # критерий остановки при отсутствии улучшений
        if params.no_improve > 0 and since_improve >= params.no_improve:
            break

        t *= params.t_cooling
        seg_counter += 1

        if seg_counter >= params.segment_size:
            seg_counter = 0
            for name in w_destroy:
                if used_destroy[name] > 0:
                    w_destroy[name] = max(
                        (1 - params.reaction) * w_destroy[name]
                        + params.reaction * score_destroy[name] / used_destroy[name],
                        0.01,
                    )
            for name in w_repair:
                if used_repair[name] > 0:
                    w_repair[name] = max(
                        (1 - params.reaction) * w_repair[name]
                        + params.reaction * score_repair[name] / used_repair[name],
                        0.01,
                    )
            for name in score_destroy:
                score_destroy[name] = 0.0
                score_repair[name] = 0.0
            for name in used_destroy:
                used_destroy[name] = 0
                used_repair[name] = 0

    best.iterations_done = iters_done
    return best