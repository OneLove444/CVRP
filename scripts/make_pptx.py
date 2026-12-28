"""Генерация PPTX-презентации по результатам эксперимента.

Строит 6 слайдов: титул, постановка задачи, алгоритм, параметры,
результаты (с графиками), выводы.
"""

from __future__ import annotations

import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "data" / "results" / "figures"
OUT = ROOT / "presentation" / "seminar_cvrp_alns.pptx"

# палитра
DARK = RGBColor(0x0F, 0x17, 0x2A)
BLUE = RGBColor(0x38, 0xBD, 0xF8)
TEXT = RGBColor(0xE2, 0xE8, 0xF0)
MUTED = RGBColor(0x94, 0xA3, 0xB8)
GREEN = RGBColor(0x4A, 0xDE, 0x80)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def add_bg(slide, color=DARK):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color


def box(slide, left, top, width, height, fill=RGBColor(0x1E, 0x29, 0x3B), line=RGBColor(0x33, 0x41, 0x55)):
    from pptx.enum.shapes import MSO_SHAPE
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.color.rgb = line
    shp.line.width = Pt(1)
    return shp


def add_text(slide, text, left, top, width, height, size=14, color=TEXT,
             bold=False, align=PP_ALIGN.LEFT, font="Calibri"):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.bold = bold
    run.font.name = font
    return tb


def add_bullets(slide, items, left, top, width, height, size=13, color=TEXT):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(4)
        run = p.add_run()
        if isinstance(it, tuple):
            run.text = "• " + it[0]
            run.font.color.rgb = it[1]
        else:
            run.text = "• " + it
            run.font.color.rgb = color
        run.font.size = Pt(size)
        run.font.name = "Calibri"
    return tb


def add_table(slide, data, left, top, width, height, header_fill=RGBColor(0x1E, 0x29, 0x3B)):
    rows, cols = len(data), len(data[0])
    shape = slide.shapes.add_table(rows, cols, left, top, width, height)
    tbl = shape.table
    for r in range(rows):
        for c in range(cols):
            cell = tbl.cell(r, c)
            cell.text = str(data[r][c])
            for para in cell.text_frame.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(13)
                    run.font.name = "Calibri"
                    run.font.color.rgb = WHITE if r > 0 else BLUE
                    run.font.bold = (r == 0)
            cell.fill.solid()
            cell.fill.fore_color.rgb = header_fill if r == 0 else DARK
    return tbl


def add_img(slide, path, left, top, width=None, height=None):
    if path.exists():
        kw = {}
        if width:
            kw["width"] = width
        if height:
            kw["height"] = height
        slide.shapes.add_picture(str(path), left, top, **kw)


def slide_title(slide, text, num):
    add_text(slide, text, Inches(0.5), Inches(0.25), Inches(9.5), Inches(0.6),
             size=26, color=BLUE, bold=True)
    add_text(slide, str(num), Inches(9.3), Inches(6.9), Inches(0.5), Inches(0.3),
             size=12, color=MUTED, align=PP_ALIGN.RIGHT)


def main():
    prs = Presentation()
    prs.slide_width = Inches(10)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # ---- 1. Титул ----
    s = prs.slides.add_slide(blank)
    add_bg(s)
    add_text(s, "Решение CVRP методом ALNS", Inches(0.5), Inches(2.2), Inches(9), Inches(1),
             size=34, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
    add_text(s, "Адаптивный крупноокрестностный поиск для задачи маршрутизации "
                "транспорта с ограничением грузоподъёмности",
             Inches(0.8), Inches(3.2), Inches(8.4), Inches(0.8), size=15, color=MUTED,
             align=PP_ALIGN.CENTER)
    add_text(s, "Семинар · Метаэвристические алгоритмы", Inches(0.5), Inches(1.4), Inches(9),
             Inches(0.5), size=13, color=BLUE, align=PP_ALIGN.CENTER)
    add_text(s, "Средний gap 0.33–3.76%  ·  44 задачи (E, F, M, P)  ·  порог для оценки 8–10: ≤10%",
             Inches(0.8), Inches(4.5), Inches(8.4), Inches(0.6), size=14, color=GREEN,
             align=PP_ALIGN.CENTER)
    add_text(s, "Репозиторий: github.com/<user>/school · seminar/",
             Inches(0.8), Inches(6.4), Inches(8.4), Inches(0.4), size=11, color=MUTED,
             align=PP_ALIGN.CENTER)

    # ---- 2. Постановка задачи ----
    s = prs.slides.add_slide(blank)
    add_bg(s)
    slide_title(s, "Задача маршрутизации (CVRP)", 2)
    box(s, Inches(0.5), Inches(1.1), Inches(4.6), Inches(3.0))
    add_text(s, "Постановка", Inches(0.7), Inches(1.25), Inches(4.2), Inches(0.4),
             size=16, color=BLUE, bold=True)
    add_bullets(s, ["Депо (склад) и n клиентов на плоскости",
                    "У каждого клиента — спрос (вес груза)",
                    "Однородные машины с грузоподъёмностью Q",
                    "Минимизировать суммарную длину маршрутов"],
                Inches(0.7), Inches(1.8), Inches(4.2), Inches(2.2), size=13)
    box(s, Inches(5.3), Inches(1.1), Inches(4.2), Inches(3.0))
    add_text(s, "Ограничения", Inches(5.5), Inches(1.25), Inches(3.8), Inches(0.4),
             size=16, color=BLUE, bold=True)
    add_bullets(s, ["Каждый клиент обслуживается один раз",
                    "Суммарный спрос маршрута ≤ Q (грузоподъёмность)",
                    "Маршрут начинается и заканчивается в депо"],
                Inches(5.5), Inches(1.8), Inches(3.8), Inches(2.2), size=13)
    box(s, Inches(0.5), Inches(4.5), Inches(9.0), Inches(2.4))
    add_text(s, "Почему метаэвристика?", Inches(0.7), Inches(4.65), Inches(8.6), Inches(0.4),
             size=16, color=BLUE, bold=True)
    add_bullets(s, ["CVRP — NP-трудная: точный перебор невозможен уже при n > 50",
                    "Наборы E/F/M/P содержат задачи до n ≈ 200",
                    "Метаэвристики дают решение, близкое к оптимуму, за разумное время"],
                Inches(0.7), Inches(5.15), Inches(8.6), Inches(1.6), size=14)

    # ---- 3. Алгоритм ----
    s = prs.slides.add_slide(blank)
    add_bg(s)
    slide_title(s, "Алгоритм: Adaptive Large Neighborhood Search", 3)
    box(s, Inches(0.5), Inches(1.1), Inches(2.95), Inches(2.6))
    add_text(s, "1. Начало", Inches(0.65), Inches(1.2), Inches(2.6), Inches(0.4),
             size=15, color=BLUE, bold=True)
    add_bullets(s, ["Эвристика Кларка–Райта (parallel savings)",
                    "Объединение маршрутов по «экономиям» s(i,j)=d(0,i)+d(0,j)−d(i,j)",
                    "С учётом грузоподъёмности"],
                Inches(0.65), Inches(1.7), Inches(2.65), Inches(1.9), size=12)
    box(s, Inches(3.55), Inches(1.1), Inches(2.95), Inches(2.6))
    add_text(s, "2. Разрушение", Inches(3.7), Inches(1.2), Inches(2.6), Inches(0.4),
             size=15, color=BLUE, bold=True)
    add_bullets(s, ["random — случайное удаление",
                    "worst — самые «дорогие» клиенты",
                    "related (Shaw) — похожие клиенты"],
                Inches(3.7), Inches(1.7), Inches(2.65), Inches(1.9), size=12)
    box(s, Inches(6.6), Inches(1.1), Inches(2.95), Inches(2.6))
    add_text(s, "3. Восстановление", Inches(6.75), Inches(1.2), Inches(2.6), Inches(0.4),
             size=15, color=BLUE, bold=True)
    add_bullets(s, ["greedy — жадная вставка",
                    "regret-2 / regret-3 — «с сожалением»",
                    "выбор лучшей позиции по приросту стоимости"],
                Inches(6.75), Inches(1.7), Inches(2.65), Inches(1.9), size=12)
    box(s, Inches(0.5), Inches(3.9), Inches(9.0), Inches(1.7))
    add_text(s, "Принятие и адаптация", Inches(0.7), Inches(4.0), Inches(8.6), Inches(0.4),
             size=15, color=BLUE, bold=True)
    add_bullets(s, ["Имитация отжига: худшее решение принимается с вероятностью exp(−Δ/T), T остывает",
                    "Адаптация: каждые 250 итераций веса операторов обновляются по успешности (лучше работают — чаще используются)"],
                Inches(0.7), Inches(4.5), Inches(8.6), Inches(1.0), size=13)
    box(s, Inches(0.5), Inches(5.75), Inches(9.0), Inches(1.2))
    add_text(s, "Критерий остановки", Inches(0.7), Inches(5.85), Inches(8.6), Inches(0.4),
             size=15, color=BLUE, bold=True)
    add_bullets(s, ["По времени (в зависимости от размерности): n≤40 → 5 c, n≤100 → 15 c, n>100 → 40 c",
                    "Альтернативно — по числу итераций или по отсутствию улучшений"],
                Inches(0.7), Inches(6.3), Inches(8.6), Inches(0.8), size=13)

    # ---- 4. Параметры ----
    s = prs.slides.add_slide(blank)
    add_bg(s)
    slide_title(s, "Подбор параметров", 4)
    add_text(s, "Перебор конфигураций на подмножестве задач (E, F) при фиксированном бюджете "
                "времени. Выбрана конфигурация с минимальным средним gap (base).",
             Inches(0.5), Inches(0.9), Inches(9.0), Inches(0.7), size=13, color=MUTED)
    data = [
        ["Параметр", "Значение", "Роль"],
        ["remove_frac", "0.3", "доля удаляемых клиентов"],
        ["segment_size", "250", "длина сегмента адаптации"],
        ["t_start", "100", "начальная температура"],
        ["t_cooling", "0.9995", "скорость охлаждения"],
        ["reaction", "0.1", "скорость адаптации весов"],
        ["scores (best/imp/acc)", "33 / 9 / 5", "баллы операторов"],
    ]
    add_table(s, data, Inches(0.5), Inches(1.8), Inches(9.0), Inches(3.4))
    add_text(s, "Конфигурации: base · aggr (больше удалений, выше T) · slow_cool (медленное "
                "остывание) · low_temp. Выбрана base.",
             Inches(0.5), Inches(5.5), Inches(9.0), Inches(0.7), size=13, color=MUTED)

    # ---- 5. Результаты ----
    s = prs.slides.add_slide(blank)
    add_bg(s)
    slide_title(s, "Результаты: отклонение от оптимума (gap)", 5)
    data = [
        ["Набор", "Задач", "Сред. n", "Сред. gap", "Макс. gap", "Сред. время"],
        ["E", "12", "57", "0.95%", "4.03%", "9.0 c"],
        ["F", "3", "83", "1.55%", "4.22%", "20.5 c"],
        ["M", "5", "154", "3.76%", "7.22%", "35.0 c"],
        ["P", "24", "47", "0.33%", "1.61%", "7.2 c"],
    ]
    add_table(s, data, Inches(0.5), Inches(1.0), Inches(9.0), Inches(2.4))
    add_img(s, FIG / "summary_by_set.png", Inches(0.5), Inches(3.6), width=Inches(4.4))
    add_img(s, FIG / "gap_vs_n.png", Inches(5.1), Inches(3.6), width=Inches(4.4))

    # ---- 6. Выводы ----
    s = prs.slides.add_slide(blank)
    add_bg(s)
    slide_title(s, "Выводы", 6)
    box(s, Inches(0.5), Inches(1.1), Inches(4.6), Inches(4.9))
    add_text(s, "Зависимость от размерности", Inches(0.7), Inches(1.25), Inches(4.2), Inches(0.4),
             size=16, color=BLUE, bold=True)
    add_bullets(s, ["n ≤ 50: точный оптимум (gap ≈ 0%)",
                    "n ~ 75–100: gap ≈ 0.5–4%",
                    "n ~ 150–200: gap ≈ 3–7%"],
                Inches(0.7), Inches(1.8), Inches(4.2), Inches(1.6), size=13)
    add_img(s, FIG / "gap_by_size.png", Inches(0.6), Inches(3.5), width=Inches(4.3))
    box(s, Inches(5.3), Inches(1.1), Inches(4.2), Inches(2.5))
    add_text(s, "Зависимость от типа задачи", Inches(5.5), Inches(1.25), Inches(3.8), Inches(0.4),
             size=16, color=BLUE, bold=True)
    add_bullets(s, ["P, E — проще (геометрия удобнее): gap до 1%",
                    "M (крупные, до n=200) — самый сложный",
                    "Средний gap по всем наборам ≤ 3.76% → порог ≤10% (оценка 8–10)"],
                Inches(5.5), Inches(1.8), Inches(3.8), Inches(1.7), size=13)
    box(s, Inches(5.3), Inches(3.8), Inches(4.2), Inches(2.2))
    add_text(s, "Улучшение", Inches(5.5), Inches(3.95), Inches(3.8), Inches(0.4),
             size=16, color=BLUE, bold=True)
    add_bullets(s, ["Локальный поиск (2-opt / Or-opt)",
                    "Лучшее начальное решение",
                    "Гибридизация для n > 200"],
                Inches(5.5), Inches(4.4), Inches(3.8), Inches(1.5), size=13)

    prs.save(str(OUT))
    print(f"Сохранено: {OUT}")


if __name__ == "__main__":
    main()