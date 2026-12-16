# -*- coding: utf-8 -*-
"""Расчёт надёжности системы из шести одинаковых элементов."""

import math
import tkinter as tk
from tkinter import messagebox, ttk


ELEMENTS = 6
GROUP_SIZE = 3
MAX_EXTRA = 4

CONNECTIONS = {
    "series": "Последовательное",
    "parallel": "Параллельное",
    "mixed": "Смешанное (2×3)",
}

RESERVE_MODES = {
    "none": "Без резервирования",
    "general": "Общее",
    "separate": "Раздельное",
    "mixed": "Смешанное",
}

BASE_FILL = "#dcecff"
BASE_OUTLINE = "#3b6e9e"
RESERVE_FILL = "#ffe2c4"
RESERVE_OUTLINE = "#b26b00"
WIRE_COLOR = "#333333"
WINDOW_FONT = ("Segoe UI", 8)
SMALL_FONT = ("Segoe UI", 7)


def base_probability(p, connection):
    """Вероятность безотказной работы основной схемы из 6 элементов."""
    q = 1 - p
    if connection == "series":
        return p ** ELEMENTS
    if connection == "parallel":
        return 1 - q ** ELEMENTS
    # Смешанная схема: две последовательные группы по три параллельных элемента.
    return (1 - q ** GROUP_SIZE) ** 2


def general_reserve_probability(p, connection):
    """Общее резервирование: вторая копия всей системы."""
    p0 = base_probability(p, connection)
    return 1 - (1 - p0) ** 2


def separate_reserve_probability(p, connection):
    """Раздельное резервирование: у каждого элемента есть один резервный."""
    p_pair = 1 - (1 - p) ** 2
    return base_probability(p_pair, connection)


def group_label(group):
    """Подпись группы элементов, например 1–3."""
    return f"{group[0]}–{group[1]}"


def groups_label(groups):
    """Подпись выбранных групп, например 1–2 + 4–5."""
    return " + ".join(group_label(group) for group in groups)


def group_members(groups):
    """Множество номеров элементов во всех выбранных группах."""
    members = set()
    for group in groups or ():
        members.update(range(group[0], group[1] + 1))
    return members


def find_groups(connection, label):
    """Находит набор групп по его подписи для выбранного соединения."""
    for groups in group_options(connection):
        if groups_label(groups) == label:
            return groups
    return None


def allowed_groups(connection):
    """Допустимые отдельные группы для общего резервирования."""
    if connection == "series":
        return [
            (start, end)
            for start in range(1, ELEMENTS + 1)
            for end in range(start + 1, min(start + MAX_EXTRA, ELEMENTS + 1))
        ]
    if connection == "mixed":
        return [
            (first, last)
            for start, end in ((1, 3), (4, 6))
            for first in range(start, end + 1)
            for last in range(first + 1, end + 1)
        ]
    return []


def group_options(connection):
    """Допустимые наборы групп: одна группа или две группы по два элемента."""
    blocks = allowed_groups(connection)
    options = [(block,) for block in blocks]
    for index, first in enumerate(blocks):
        first_members = set(range(first[0], first[1] + 1))
        for second in blocks[index + 1:]:
            second_members = set(range(second[0], second[1] + 1))
            if first_members & second_members:
                continue
            if len(first_members) + len(second_members) <= MAX_EXTRA:
                options.append((first, second))
    return options


def mixed_extra_count(connection, groups=None, individuals=None, parallel_extra=0):
    """Сколько резервных элементов добавляется в смешанном режиме."""
    if connection == "parallel":
        return parallel_extra
    return len(group_members(groups)) + len(individuals or ())


def mixed_probability(p, connection, groups=None, individuals=None, parallel_extra=0):
    """Смешанное резервирование с выбором резервируемых элементов."""
    q = 1 - p
    individuals = set(individuals or ())

    if connection == "parallel":
        # В параллельной схеме все элементы просто включаются параллельно.
        return 1 - q ** (ELEMENTS + parallel_extra)

    groups = tuple(groups or ())
    group_elements = group_members(groups)

    if len(group_elements) + len(individuals) > MAX_EXTRA:
        raise ValueError(f"Можно добавить не более {MAX_EXTRA} резервных элементов.")
    if group_elements & individuals:
        raise ValueError("Элементы группы не должны выбираться повторно.")

    if connection == "series":
        probability = p ** (ELEMENTS - len(group_elements) - len(individuals))
        for group in groups:
            # Каждая выбранная группа резервируется одной копией.
            group_size = group[1] - group[0] + 1
            probability *= 1 - (1 - p ** group_size) ** 2
        probability *= (1 - q ** 2) ** len(individuals)
        return probability

    # Смешанная схема 2×3: считаем резервные элементы в каждой группе.
    group1_extra = 0
    group2_extra = 0
    for group in groups:
        members = group_members((group,))
        if all(number <= GROUP_SIZE for number in members):
            group1_extra += len(members)
        elif all(number > GROUP_SIZE for number in members):
            group2_extra += len(members)
        else:
            raise ValueError("Группа должна входить в одну из групп 1–3 или 4–6.")

    for number in individuals:
        if number <= GROUP_SIZE:
            group1_extra += 1
        else:
            group2_extra += 1

    return (
        1 - q ** (GROUP_SIZE + group1_extra)
    ) * (1 - q ** (GROUP_SIZE + group2_extra))


def calculate(lam, t, connection, reserve, groups=None, individuals=None, parallel_extra=0):
    """Возвращает все числа, которые показывает программа."""
    p = math.exp(-lam * t)
    q = 1 - p

    if reserve == "none":
        probability = base_probability(p, connection)
    elif reserve == "general":
        probability = general_reserve_probability(p, connection)
    elif reserve == "separate":
        probability = separate_reserve_probability(p, connection)
    else:
        probability = mixed_probability(
            p, connection, groups, individuals, parallel_extra
        )

    if reserve == "mixed":
        extra = mixed_extra_count(connection, groups, individuals, parallel_extra)
    else:
        extra = extra_elements(reserve)

    return {
        "p": p,
        "q": q,
        "probability": probability,
        "extra": extra,
        "total": ELEMENTS + extra,
    }


def extra_elements(reserve):
    """Количество добавляемых резервных элементов."""
    if reserve in ("general", "separate"):
        return ELEMENTS
    return 0


def number_text(value):
    """Число с запятой в качестве десятичного разделителя."""
    return f"{value:.9f}".replace(".", ",")


def read_positive(text, name):
    """Читает положительное число из поля ввода."""
    try:
        value = float(text.strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"Поле «{name}» должно быть числом.")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"Поле «{name}» должно быть положительным числом.")
    return value


HELP_TEXT = """# Расчёт надёжности системы из 6 элементов

# 1. Что делает программа
Программа рассчитывает вероятность безотказной работы системы из шести одинаковых невосстанавливаемых элементов за заданное время. Все элементы имеют постоянную интенсивность отказов; отказы независимы, восстановление не учитывается.

# 2. Какие параметры вводит пользователь
• Интенсивность отказов λ, 1/ч — положительное число.
• Время работы t, ч — положительное число.
В полях можно использовать запятую или точку. Для одного элемента:
p = exp(−λt), q = 1 − p,
где p — вероятность безотказной работы, q — вероятность отказа.

# 3. Что можно выбрать
Соединение:
• последовательное — все 6 элементов включены последовательно;
• параллельное — все 6 элементов включены параллельно;
• смешанное (2×3) — две последовательные группы по три параллельных элемента.

Резервирование:
• без резервирования — 0 дополнительных элементов;
• общее — вторая копия всей системы, 6 дополнительных элементов;
• раздельное — по одному резервному элементу на каждый исходный, 6 дополнительных элементов;
• смешанное — от 0 до 4 резервных элементов.

# 4. Настройка смешанного резервирования
Для последовательного и смешанного соединений:
• флажки 1–6 — выбранные элементы резервируются отдельно (параллельно каждому);
• поле «Группы (целиком)» — выбранная группа или две группы резервируются целиком.
Для последовательной схемы можно выбрать одну группу из 2–4 элементов или две непересекающиеся группы по 2 элемента. Для схемы 2×3 — одну группу из 2–3 элементов внутри 1–3 или 4–6 либо две группы по 2 элемента (по одной в каждой из групп 1–3 и 4–6).
Запись «1–2 + 4–5» означает две отдельные группы по два элемента.
Всего можно добавить не более 4 резервных элементов. Элементы выбранных групп блокируются для отдельных флажков; при достижении четырёх резервов остальные флажки также блокируются.
Для параллельного соединения в смешанном режиме задаётся только количество добавляемых элементов (0–4).
Если в смешанном режиме ничего не выбрано, расчёт выполняется для исходной схемы.

# 5. Как получить результат
Нажмите «Рассчитать». Программа выведет:
• P(t) — суммарную вероятность безотказной работы системы;
• Q(t) = 1 − P(t) — вероятность отказа;
• p — вероятность безотказной работы одного элемента;
• количество добавленных и общее количество элементов.
После изменения параметров, соединения, режима или настройки резервов результат сбрасывается — снова нажмите «Рассчитать».

# 6. Схемы
В окне показаны две схемы: слева основная, справа — с учётом резерва. Синие элементы — основные, оранжевые — резервные, штрих у номера означает резервный элемент. Схемы перерисовываются автоматически.

# 7. Формулы и допущения
Последовательное соединение: P = p⁶.
Параллельное: P = 1 − q⁶.
Смешанное 2×3: P = (1 − q³)².
Общее резервирование: P = 1 − (1 − P₀)².
Раздельное резервирование: p заменяется на p′ = 1 − q².
Смешанное резервирование: от 0 до 4 резервов распределяются между отдельными элементами и группами. Каждая группа резервируется отдельной копией.
Отказы независимы, интенсивность отказов постоянна, восстановление не учитывается.
"""


def draw_element(
    canvas, cx, cy, text, width, height, reserve=False, font=WINDOW_FONT
):
    """Рисует прямоугольный элемент схемы с подписью."""
    fill = RESERVE_FILL if reserve else BASE_FILL
    outline = RESERVE_OUTLINE if reserve else BASE_OUTLINE
    canvas.create_rectangle(
        cx - width / 2,
        cy - height / 2,
        cx + width / 2,
        cy + height / 2,
        fill=fill,
        outline=outline,
        width=1,
    )
    if text:
        canvas.create_text(cx, cy, text=text, font=font)


def draw_wire(canvas, x1, y1, x2, y2):
    """Рисует соединительную линию схемы."""
    canvas.create_line(x1, y1, x2, y2, fill=WIRE_COLOR, width=2)


def draw_connection(canvas, connection):
    """Рисует выбранную схему соединения шести элементов."""
    canvas.delete("all")

    if connection == "series":
        xs = [45, 107, 169, 231, 293, 355]
        y = 70
        draw_wire(canvas, 10, y, xs[0] - 17, y)
        for i, x in enumerate(xs):
            draw_element(canvas, x, y, str(i + 1), 34, 26)
            if i < len(xs) - 1:
                draw_wire(canvas, x + 17, y, xs[i + 1] - 17, y)
        draw_wire(canvas, xs[-1] + 17, y, 390, y)
        canvas.create_text(200, 122, text="6 элементов последовательно", font=SMALL_FONT)

    elif connection == "parallel":
        left, right = 65, 335
        draw_wire(canvas, left, 18, left, 132)
        draw_wire(canvas, right, 18, right, 132)
        ys = [28, 47, 66, 85, 104, 123]
        draw_wire(canvas, 10, 75, left, 75)
        draw_wire(canvas, right, 75, 390, 75)
        for i, y in enumerate(ys):
            draw_wire(canvas, left, y, 185, y)
            draw_element(
                canvas, 200, y, str(i + 1), 30, 15, font=SMALL_FONT
            )
            draw_wire(canvas, 215, y, right, y)
        canvas.create_text(200, 136, text="6 элементов параллельно", font=SMALL_FONT)

    else:
        left1, right1 = 65, 180
        left2, right2 = 245, 355
        ys = [38, 75, 112]
        draw_wire(canvas, 10, 75, left1, 75)
        draw_wire(canvas, right1, 75, left2, 75)
        draw_wire(canvas, right2, 75, 390, 75)

        draw_wire(canvas, left1, 25, left1, 125)
        draw_wire(canvas, right1, 25, right1, 125)
        draw_wire(canvas, left2, 25, left2, 125)
        draw_wire(canvas, right2, 25, right2, 125)

        for group, (left, right, box_x, first_number) in enumerate(
            [
                (left1, right1, 122, 1),
                (left2, right2, 300, 4),
            ],
            start=1,
        ):
            for number, y in enumerate(ys, start=first_number):
                draw_wire(canvas, left, y, box_x - 15, y)
                draw_element(canvas, box_x, y, str(number), 30, 20)
                draw_wire(canvas, box_x + 15, y, right, y)
            canvas.create_text(box_x, 14, text=f"Группа {group}", font=SMALL_FONT)

        canvas.create_text(
            200,
            136,
            text="2×3: две последовательные группы по 3 параллельных элемента",
            font=SMALL_FONT,
        )


def draw_mixed_reserve(canvas, connection, groups=None, individuals=None, parallel_extra=0):
    """Рисует итоговую схему для настроенного смешанного резервирования."""
    individuals = set(individuals or ())
    groups = tuple(groups or ())

    if connection == "series":
        xs = [40, 101, 162, 223, 284, 345]
        y_main, y_res = 55, 105
        box_w, box_h = 30, 22

        draw_wire(canvas, 10, y_main, xs[0] - box_w / 2, y_main)
        for number, x in enumerate(xs, start=1):
            draw_element(canvas, x, y_main, str(number), box_w, box_h, font=SMALL_FONT)
            if number < ELEMENTS:
                draw_wire(
                    canvas, x + box_w / 2, y_main, xs[number] - box_w / 2, y_main
                )
        draw_wire(canvas, xs[-1] + box_w / 2, y_main, 390, y_main)

        for group in groups:
            first, last = group
            left_node = xs[first - 1] - box_w / 2
            right_node = xs[last - 1] + box_w / 2
            draw_wire(canvas, left_node, y_main, left_node, y_res)
            draw_wire(canvas, right_node, y_main, right_node, y_res)
            for number in range(first, last + 1):
                x = xs[number - 1]
                draw_element(
                    canvas, x, y_res, f"{number}′", box_w, box_h, True, SMALL_FONT
                )
                if number < last:
                    draw_wire(
                        canvas,
                        x + box_w / 2,
                        y_res,
                        xs[number] - box_w / 2,
                        y_res,
                    )

        for number in sorted(individuals):
            x = xs[number - 1]
            draw_wire(canvas, x - box_w / 2, y_main, x - box_w / 2, y_res)
            draw_wire(canvas, x + box_w / 2, y_main, x + box_w / 2, y_res)
            draw_element(
                canvas, x, y_res, f"{number}′", box_w, box_h, True, SMALL_FONT
            )

        parts = []
        if groups:
            word = "группа" if len(groups) == 1 else "группы"
            parts.append(f"{word} {groups_label(groups)}")
        if individuals:
            word = "элемент" if len(individuals) == 1 else "элементы"
            parts.append(f"{word} {', '.join(map(str, sorted(individuals)))}")
        if parts:
            caption = f"Резерв: {'; '.join(parts)}"
        else:
            caption = "Резервные элементы не выбраны"
        canvas.create_text(200, 12, text=caption, font=SMALL_FONT, fill="#444444")

    elif connection == "mixed":
        reserved = set(individuals)
        reserved.update(group_members(groups))

        main_groups = ((1, 2, 3), (4, 5, 6))
        centers = (125, 300)
        buses = ((65, 185), (245, 355))
        top, bottom = 25, 125

        for group_number, (main, center, (left, right)) in enumerate(
            zip(main_groups, centers, buses), start=1
        ):
            reserve = [number for number in main if number in reserved]
            labels = [str(number) for number in main] + [
                f"{number}′" for number in reserve
            ]

            count = len(labels)
            spacing = (bottom - top) / (count - 1)
            box_h = min(18, spacing - 3)
            ys = [top + number * spacing for number in range(count)]
            bus_top = ys[0] - box_h / 2 - 1
            bus_bottom = ys[-1] + box_h / 2 + 1
            draw_wire(canvas, left, bus_top, left, bus_bottom)
            draw_wire(canvas, right, bus_top, right, bus_bottom)

            for number, y in enumerate(ys):
                draw_wire(canvas, left, y, center - 15, y)
                draw_element(
                    canvas,
                    center,
                    y,
                    labels[number],
                    30,
                    box_h,
                    number >= 3,
                    SMALL_FONT,
                )
                draw_wire(canvas, center + 15, y, right, y)

            canvas.create_text(
                center, 9, text=f"Группа {group_number}", font=SMALL_FONT
            )

        draw_wire(canvas, 15, 75, 65, 75)
        draw_wire(canvas, 185, 75, 245, 75)
        draw_wire(canvas, 355, 75, 385, 75)

    else:
        count = parallel_extra
        labels = [str(number) for number in range(1, ELEMENTS + 1)]
        labels += [f"{number}′" for number in range(1, count + 1)]
        full_count = len(labels)
        xs = [
            55 + number * (345 - 55) / (full_count - 1)
            for number in range(full_count)
        ]

        draw_wire(canvas, 35, 35, 365, 35)
        draw_wire(canvas, 35, 115, 365, 115)
        draw_wire(canvas, 10, 35, 35, 35)
        draw_wire(canvas, 365, 115, 385, 115)

        for number, x in enumerate(xs):
            draw_wire(canvas, x, 35, x, 62)
            draw_element(
                canvas, x, 75, labels[number], 22, 26, number >= ELEMENTS, SMALL_FONT
            )
            draw_wire(canvas, x, 88, x, 115)

        if count:
            caption = f"Добавлено резервных элементов: {count}"
        else:
            caption = "Резервные элементы не добавлены"
        canvas.create_text(200, 13, text=caption, font=SMALL_FONT)


def draw_reserve(
    canvas,
    reserve,
    connection,
    groups=None,
    individuals=None,
    parallel_extra=0,
):
    """Рисует выбранный вид резервирования."""
    canvas.delete("all")

    if reserve == "none":
        draw_element(canvas, 200, 68, "Основная система\n6 элементов", 180, 52)
        canvas.create_text(
            200, 123, text="Резервные элементы не добавляются", font=SMALL_FONT
        )

    elif reserve == "general":
        left, right = 55, 340
        draw_wire(canvas, left, 24, left, 122)
        draw_wire(canvas, right, 24, right, 122)
        draw_wire(canvas, 10, 73, left, 73)
        draw_wire(canvas, right, 73, 390, 73)

        draw_wire(canvas, left, 48, 117, 48)
        draw_element(canvas, 197, 48, "Основная система\n6 элементов", 160, 38)
        draw_wire(canvas, 277, 48, right, 48)

        draw_wire(canvas, left, 98, 117, 98)
        draw_element(
            canvas, 197, 98, "Резервная копия\n6 элементов", 160, 38, True
        )
        draw_wire(canvas, 277, 98, right, 98)

        canvas.create_text(
            200, 137, text="Добавляется вторая копия системы: 6 элементов", font=SMALL_FONT
        )

    elif reserve == "separate":
        centers = [42, 105, 168, 231, 294, 357]
        for i, x in enumerate(centers):
            draw_wire(canvas, x - 20, 38, x + 20, 38)
            draw_wire(canvas, x - 20, 94, x + 20, 94)
            for dx, label, reserve in (
                (-10, str(i + 1), False),
                (10, f"{i + 1}′", True),
            ):
                draw_element(
                    canvas, x + dx, 66, label, 14, 26, reserve, SMALL_FONT
                )
                draw_wire(canvas, x + dx, 38, x + dx, 53)
                draw_wire(canvas, x + dx, 79, x + dx, 94)

        canvas.create_text(
            200,
            116,
            text="Каждый элемент схемы слева заменяется парой",
            font=SMALL_FONT,
        )
        canvas.create_text(
            200,
            133,
            text="i′ — резервный элемент, всего добавлено 6",
            font=SMALL_FONT,
        )

    else:
        draw_mixed_reserve(canvas, connection, groups, individuals, parallel_extra)


def main():
    window = tk.Tk()
    window.title("Расчёт надёжности системы из 6 элементов")
    window.geometry("900x770")
    window.minsize(860, 770)

    lam_var = tk.StringVar(value="0,00003")
    time_var = tk.StringVar(value="1000")
    connection_var = tk.StringVar(value="mixed")
    reserve_var = tk.StringVar(value="mixed")

    info_var = tk.StringVar()
    result_p_var = tk.StringVar(value="—")
    details_var = tk.StringVar(value="Нажмите «Рассчитать».")

    mixed_group_var = tk.StringVar(value="1–3")
    mixed_element_vars = {
        number: tk.BooleanVar(value=(number == 4))
        for number in range(1, ELEMENTS + 1)
    }
    mixed_parallel_var = tk.StringVar(value="4")
    mixed_count_var = tk.StringVar(value="")

    def current_mixed_config():
        connection = connection_var.get()
        if connection == "parallel":
            return {
                "groups": (),
                "individuals": set(),
                "parallel_extra": int(mixed_parallel_var.get()),
            }

        groups = find_groups(connection, mixed_group_var.get())
        individuals = {
            number for number, variable in mixed_element_vars.items() if variable.get()
        }
        if groups:
            individuals -= group_members(groups)
        return {"groups": groups, "individuals": individuals, "parallel_extra": 0}

    def current_extra():
        if reserve_var.get() == "mixed":
            return mixed_extra_count(connection_var.get(), **current_mixed_config())
        return extra_elements(reserve_var.get())

    def update_info():
        connection = connection_var.get()
        reserve = reserve_var.get()
        config = current_mixed_config()
        extra = current_extra()
        text = f"Соединение: «{CONNECTIONS[connection]}». Резервирование: «{RESERVE_MODES[reserve]}»."
        if reserve == "mixed" and connection != "parallel":
            if config["groups"]:
                word = "группа" if len(config["groups"]) == 1 else "группы"
                text += f" Общий резерв: {word} {groups_label(config['groups'])}."
            if config["individuals"]:
                numbers = ", ".join(map(str, sorted(config["individuals"])))
                text += f" По отдельности: {numbers}."
            if not config["groups"] and not config["individuals"]:
                text += " Резервные элементы не выбраны."
        text += f" Резервных элементов: {extra}, всего элементов: {ELEMENTS + extra}."
        info_var.set(text)

    def clear_result():
        result_p_var.set("—")
        details_var.set("Нажмите «Рассчитать».")

    def draw_current_reserve():
        draw_reserve(
            reserve_canvas,
            reserve_var.get(),
            connection_var.get(),
            **current_mixed_config(),
        )

    def redraw_schemes():
        draw_connection(base_canvas, connection_var.get())
        draw_current_reserve()

    def on_mode_change():
        refresh_mixed()
        update_info()
        redraw_schemes()
        clear_result()

    def on_mixed_config_change(event=None):
        refresh_mixed()
        update_info()
        draw_current_reserve()
        clear_result()

    def on_calculate():
        try:
            lam = read_positive(lam_var.get(), "Интенсивность отказов λ")
            t = read_positive(time_var.get(), "Время работы t")
        except ValueError as error:
            messagebox.showerror("Ошибка ввода", str(error))
            return

        result = calculate(
            lam,
            t,
            connection_var.get(),
            reserve_var.get(),
            **current_mixed_config(),
        )
        result_p_var.set(number_text(result["probability"]))
        details_var.set(
            f"Вероятность безотказной работы элемента p = {number_text(result['p'])}\n"
            f"Вероятность отказа системы Q = 1 − P = {number_text(1 - result['probability'])}\n"
            f"Добавлено резервных элементов: {result['extra']}, всего элементов: {result['total']}"
        )

    def add_radios(parent, choices, variable):
        for key, label in choices.items():
            ttk.Radiobutton(
                parent,
                text=label,
                value=key,
                variable=variable,
                command=on_mode_change,
            ).pack(anchor="w", pady=2)

    def make_canvas(parent):
        canvas = tk.Canvas(
            parent,
            width=400,
            height=150,
            bg="white",
            highlightthickness=1,
            highlightbackground="#a0a0a0",
        )
        canvas.pack()
        return canvas

    def show_help():
        help_window = tk.Toplevel(window)
        help_window.title("Справка по программе")
        help_window.minsize(620, 420)
        x = max(0, window.winfo_rootx() + (window.winfo_width() - 780) // 2)
        y = max(0, window.winfo_rooty() + (window.winfo_height() - 620) // 2)
        help_window.geometry(f"780x620+{x}+{y}")
        help_window.transient(window)

        frame = ttk.Frame(help_window, padding=(12, 12, 12, 4))
        frame.pack(fill="both", expand=True)
        text = tk.Text(
            frame,
            wrap="word",
            font=("Segoe UI", 10),
            padx=10,
            pady=8,
            relief="flat",
        )
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)

        text.tag_configure(
            "heading",
            font=("Segoe UI", 10, "bold"),
            foreground="#1F3864",
            spacing1=6,
        )
        for line in HELP_TEXT.splitlines():
            if line.startswith("# "):
                text.insert("end", line[2:] + "\n", "heading")
            else:
                text.insert("end", line + "\n")
        text.configure(state="disabled")
        text.focus_set()

        ttk.Button(help_window, text="Закрыть", command=help_window.destroy).pack(
            pady=(0, 10)
        )
        help_window.bind("<Escape>", lambda event: help_window.destroy())
        help_window.grab_set()

    content = ttk.Frame(window, padding=(12, 8, 12, 8))
    content.pack(fill="both", expand=True)

    # Кнопка справки над параметрами.
    top_bar = ttk.Frame(content)
    top_bar.pack(fill="x")
    ttk.Button(top_bar, text="?", width=3, command=show_help).pack(
        side="right", pady=(0, 4)
    )

    # Исходные данные.
    params = ttk.LabelFrame(
        content, text="Исходные данные", padding=(12, 8, 12, 8)
    )
    params.pack(fill="x")

    ttk.Label(params, text="Интенсивность отказов λ, 1/ч:").grid(
        row=0, column=0, sticky="w", pady=4
    )
    ttk.Entry(params, textvariable=lam_var, width=18).grid(
        row=0, column=1, sticky="w", padx=10, pady=4
    )
    ttk.Label(params, text="Время работы t, ч:").grid(
        row=0, column=2, sticky="w", padx=(20, 0), pady=4
    )
    ttk.Entry(params, textvariable=time_var, width=18).grid(
        row=0, column=3, sticky="w", padx=10, pady=4
    )

    # Выбор схемы и вида резервирования.
    choice_frame = ttk.Frame(content)
    choice_frame.pack(fill="x", pady=8)
    choice_frame.columnconfigure(0, weight=1)
    choice_frame.columnconfigure(1, weight=1)

    connection_frame = ttk.LabelFrame(
        choice_frame, text="Соединение 6 элементов", padding=10
    )
    connection_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

    add_radios(connection_frame, CONNECTIONS, connection_var)

    reserve_frame = ttk.LabelFrame(
        choice_frame, text="Вид резервирования", padding=10
    )
    reserve_frame.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

    add_radios(reserve_frame, RESERVE_MODES, reserve_var)

    # Настройка смешанного резервирования.
    mixed_frame = ttk.LabelFrame(
        content, text="Настройка смешанного резервирования", padding=10
    )

    series_controls = ttk.Frame(mixed_frame)
    series_row = ttk.Frame(series_controls)
    series_row.pack(fill="x")

    ttk.Label(series_row, text="Резерв по отдельности:").pack(side="left")
    element_checks = {}
    for number in range(1, ELEMENTS + 1):
        check = ttk.Checkbutton(
            series_row,
            text=str(number),
            variable=mixed_element_vars[number],
            command=on_mixed_config_change,
        )
        check.pack(side="left", padx=(4, 0))
        element_checks[number] = check

    ttk.Label(series_row, text="Группы (целиком):").pack(side="left", padx=(12, 0))
    group_combo = ttk.Combobox(
        series_row,
        textvariable=mixed_group_var,
        state="readonly",
        width=12,
        values=("нет",),
    )
    group_combo.pack(side="left", padx=(4, 0))
    group_combo.bind("<<ComboboxSelected>>", on_mixed_config_change)

    ttk.Label(series_row, textvariable=mixed_count_var).pack(
        side="left", padx=(12, 0)
    )
    ttk.Label(
        series_controls,
        text="Группы резервируются целиком; отмеченные элементы — каждый со своим "
        "резервом. Всего не более 4 резервных элементов.",
        foreground="#555555",
    ).pack(anchor="w", pady=(4, 0))

    parallel_controls = ttk.Frame(mixed_frame)
    parallel_row = ttk.Frame(parallel_controls)
    parallel_row.pack(fill="x")
    ttk.Label(
        parallel_row, text="Добавить резервных элементов в параллельную схему:"
    ).pack(side="left")
    parallel_combo = ttk.Combobox(
        parallel_row,
        textvariable=mixed_parallel_var,
        state="readonly",
        width=3,
        values=("0", "1", "2", "3", "4"),
    )
    parallel_combo.pack(side="left", padx=(6, 0))
    parallel_combo.bind("<<ComboboxSelected>>", on_mixed_config_change)
    ttk.Label(parallel_row, textvariable=mixed_count_var).pack(
        side="left", padx=(12, 0)
    )
    ttk.Label(
        parallel_controls,
        text="В параллельной схеме место установки не важно — учитывается только "
        "количество добавляемых элементов.",
        foreground="#555555",
    ).pack(anchor="w", pady=(4, 0))

    # Схемы для выбранных опций.
    scheme_frame = ttk.Frame(content)
    scheme_frame.pack(fill="x", pady=(0, 4))
    scheme_frame.columnconfigure(0, weight=1)
    scheme_frame.columnconfigure(1, weight=1)

    left_scheme = ttk.Frame(scheme_frame)
    left_scheme.grid(row=0, column=0, sticky="n", padx=(0, 8))
    ttk.Label(left_scheme, text="Основная схема (6 элементов)").pack()
    base_canvas = make_canvas(left_scheme)

    right_scheme = ttk.Frame(scheme_frame)
    right_scheme.grid(row=0, column=1, sticky="n", padx=(8, 0))
    ttk.Label(right_scheme, text="Схема резервирования").pack()
    reserve_canvas = make_canvas(right_scheme)

    ttk.Label(
        scheme_frame,
        text="Синие элементы — основные, оранжевые — резервные (номер со штрихом).",
        foreground="#555555",
    ).grid(row=1, column=0, columnspan=2, pady=(6, 0))

    def refresh_mixed():
        if reserve_var.get() != "mixed":
            mixed_frame.pack_forget()
            return
        if not mixed_frame.winfo_manager():
            mixed_frame.pack(fill="x", pady=(0, 8), before=scheme_frame)

        connection = connection_var.get()
        if connection == "parallel":
            series_controls.pack_forget()
            parallel_controls.pack(fill="x")
            mixed_count_var.set(
                f"Добавлено: {mixed_parallel_var.get()} из {MAX_EXTRA}"
            )
            return

        parallel_controls.pack_forget()
        series_controls.pack(fill="x")

        options = group_options(connection)
        groups = find_groups(connection, mixed_group_var.get())
        group_combo["values"] = ["нет"] + [groups_label(plan) for plan in options]
        if groups is None:
            mixed_group_var.set("нет")

        group_elements = group_members(groups)
        for number in group_elements:
            mixed_element_vars[number].set(False)

        selected = {
            number for number, variable in mixed_element_vars.items() if variable.get()
        }
        selected -= group_elements

        valid_labels = ["нет"]
        for candidate in options:
            candidate_elements = group_members(candidate)
            outside = len(selected - candidate_elements)
            if len(candidate_elements) + outside <= MAX_EXTRA:
                valid_labels.append(groups_label(candidate))
        group_combo["values"] = valid_labels

        if mixed_group_var.get() not in valid_labels:
            mixed_group_var.set("нет")
            groups = None
            group_elements = set()

        total = len(group_elements) + len(selected)
        for number, check in element_checks.items():
            if number in group_elements:
                check.state(["disabled"])
            elif total >= MAX_EXTRA and not mixed_element_vars[number].get():
                check.state(["disabled"])
            else:
                check.state(["!disabled"])

        mixed_count_var.set(f"Добавлено: {total} из {MAX_EXTRA}")

    controls = ttk.Frame(content)
    controls.pack(fill="x", pady=2)
    ttk.Label(
        controls,
        textvariable=info_var,
        justify="left",
        wraplength=720,
    ).pack(side="left", fill="x", expand=True)
    ttk.Button(controls, text="Рассчитать", command=on_calculate).pack(
        side="right", padx=(10, 0)
    )

    # Результат.
    result_frame = ttk.LabelFrame(content, text="Результат", padding=12)
    result_frame.pack(fill="x", pady=(4, 0))

    ttk.Label(
        result_frame,
        text="Суммарная вероятность безотказной работы системы P(t):",
    ).pack(anchor="w")
    ttk.Label(
        result_frame,
        textvariable=result_p_var,
        font=("Segoe UI", 22, "bold"),
    ).pack(anchor="w", pady=(2, 8))
    ttk.Label(
        result_frame,
        textvariable=details_var,
        justify="left",
    ).pack(anchor="w")

    refresh_mixed()
    update_info()
    redraw_schemes()
    on_calculate()
    window.bind("<Return>", lambda event: on_calculate())
    window.mainloop()


if __name__ == "__main__":
    main()
