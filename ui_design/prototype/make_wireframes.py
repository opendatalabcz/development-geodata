"""Draw the wireframes in ui_design/wireframes/ from real data.

Run from the repository root: python ui_design/prototype/make_wireframes.py
"""

from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd

import prototype_data as data

OUTPUT = Path(__file__).resolve().parents[1] / "wireframes"
DATE = pd.Timestamp("2019-03-01")
PERIOD = (pd.Timestamp("2018-01-01"), pd.Timestamp("2020-12-01"))
BUILDING = "23795298"

KURIM = data.load("Kuřim")
BRNO = data.load("Brno")
MONTHS = pd.date_range(data.FIRST_SNAPSHOT, KURIM["valid_from"].max(), freq="MS")
# every main map shows the same part of Kuřim (S-JTSK metres) at the same zoom
VIEW = (-602325, -1148558)
METRES_PER_PIXEL = 1.1


def num(value):
    return f"{value:,.0f}".replace(",", "\u00a0")


def pct(part, whole):
    return round(100 * part / whole) if whole else 0


def at(df, date):
    return df[data.valid_at(df, date)]


W, H = 1200, 760
INK, MUTED, LINE, PANEL, MAP = "#1f2933", "#66727f", "#c9d0d8", "#ffffff", "#eef1f4"
ACC, ACC_LIGHT, WARN = "#2563eb", "#dbe7fd", "#b45309"
SEQ = ["#dbe9f6", "#a6cbe3", "#6aaad4", "#3282be", "#0b559f"]


class Svg:
    height = H

    def __init__(self):
        self.parts = []

    def rect(self, x, y, w, h, fill=PANEL, stroke=LINE, rx=4, extra=""):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" {extra}/>')

    def text(self, x, y, s, size=13, fill=INK, bold=False, anchor="start", extra=""):
        weight = ' font-weight="bold"' if bold else ""
        self.parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}"{weight} {extra}>{escape(s)}</text>')

    def line(self, x1, y1, x2, y2, stroke=LINE, width=1, extra=""):
        self.parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{width}" {extra}/>')

    def circle(self, x, y, r, fill=ACC, stroke="none"):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')

    def raw(self, s):
        self.parts.append(s)

    def button(self, x, y, w, label, active=False, h=28):
        self.rect(x, y, w, h, ACC if active else PANEL, ACC if active else LINE)
        self.text(x + w / 2, y + h / 2 + 4, label, 12, "#fff" if active else INK, anchor="middle")

    def select(self, x, y, w, label):
        self.rect(x, y, w, 28)
        self.text(x + 10, y + 18, label, 12)
        self.text(x + w - 10, y + 18, "▾", 12, MUTED, anchor="end")

    def check(self, x, y, label, on=True, note=""):
        self.rect(x, y - 11, 13, 13, ACC if on else PANEL, ACC if on else LINE, 2)
        if on:
            self.text(x + 6.5, y, "✓", 11, "#fff", anchor="middle")
        self.text(x + 21, y, label, 12)
        if note:
            self.text(x + 230, y, note, 11, MUTED, anchor="end")

    def chip(self, x, y, label):
        w = len(label) * 6.4 + 30
        self.rect(x, y, w, 22, ACC_LIGHT, ACC, 11)
        self.text(x + 10, y + 15, label + "  ✕", 11)
        return w

    def save(self, path, title):
        height = self.height
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" '
                'font-family="Segoe UI, Arial, sans-serif">'
                f'<title>{escape(title)}</title>'
                '<defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
                '<line x1="0" y1="0" x2="0" y2="6" stroke="#9aa5b1" stroke-width="2"/></pattern></defs>'
                f'<rect width="{W}" height="{height}" fill="#f7f8fa"/>')
        path.write_text(head + "\n".join(self.parts) + "</svg>\n", encoding="utf-8", newline="\n")


def shell(title, tab, query=None, caption=True):
    s = Svg()
    s.rect(0, 0, W, 48, INK, INK, 0)
    s.text(16, 30, "Vývoj zástavby", 16, "#fff", True)
    for i, name in enumerate(["Mapa", "Analýza oblasti", "Změny"]):
        x = 310 + i * 120
        if name == tab:
            s.rect(x, 10, 112, 28, ACC, ACC)
        s.text(x + 56, 29, name, 13, "#fff", anchor="middle")
    s.rect(850, 10, 220, 28, "#fff", ACC if query else "#fff", extra='stroke-width="2"')
    if query:
        s.text(860, 29, query, 12)
        s.text(1060, 29, "✕", 12, MUTED, anchor="end")
    else:
        s.text(860, 29, "Hledat adresu, číslo, kód…", 12, MUTED)
    s.button(1082, 10, 104, "Sdílet / export")
    if caption:
        s.text(W - 12, H - 6, f"{title} · drátěný model · data RÚIAN, obec Kuřim", 11, MUTED, anchor="end")
    return s


def draw_map(s, x, y, w, h, rows, style, centre=VIEW, metres=None, scale_bar=100):
    """Draw the buildings in `rows` in a window `metres` wide; `style(row)` returns (fill, stroke)."""
    s.rect(x, y, w, h, MAP, LINE, 0)
    metres = metres or w * METRES_PER_PIXEL
    scale = w / metres
    clip = f"clip{len(s.parts)}"
    s.raw(f'<clipPath id="{clip}"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath><g clip-path="url(#{clip})">')

    def screen(px, py):
        return x + w / 2 + (px - centre[0]) * scale, y + h / 2 - (py - centre[1]) * scale

    margin_x, margin_y = metres / 2 + 60, h / scale / 2 + 60
    near = ((rows["reference_point"].x - centre[0]).abs() < margin_x) & ((rows["reference_point"].y - centre[1]).abs() < margin_y)
    for _, row in rows[near].iterrows():
        fill, stroke, *outline = style(row)
        shape = row["geometry"]
        if shape is None:
            cx, cy = screen(row["reference_point"].x, row["reference_point"].y)
            s.circle(round(cx, 1), round(cy, 1), 3.5, "#9aa5b1" if fill.startswith("url") else fill, stroke)
            continue
        path = ""
        for polygon in getattr(shape, "geoms", [shape]):
            points = [screen(px, py) for px, py in polygon.simplify(0.5).exterior.coords]
            path += "M" + "L".join(f"{a:.1f},{b:.1f}" for a, b in points) + "Z"
        s.raw(f'<path d="{path}" fill="{fill}" stroke="{stroke}" stroke-width="{outline[0] if outline else 0.8}"/>')
    s.raw("</g>")
    bar = scale_bar * scale
    s.line(x + w - 16 - bar, y + h - 10, x + w - 16, y + h - 10, INK, 2)
    s.text(x + w - 16 - bar / 2, y + h - 16, f"{scale_bar} m", 10, anchor="middle")


def slider(s, x, y, w, pos=0.59, label="březen 2019", compare=True):
    s.rect(x, y, w, 92)
    s.button(x + 12, y + 14, 34, "▶")
    s.button(x + 52, y + 14, 34, "‹")
    s.button(x + 90, y + 14, 34, "›")
    # the date is also an input: clicking it opens a date picker
    s.rect(x + 138, y + 14, 170, 28, PANEL, ACC)
    s.text(x + 150, y + 33, label, 14, bold=True)
    s.rect(x + 282, y + 21, 15, 14, PANEL, INK, 2)
    s.line(x + 282, y + 25, x + 297, y + 25, INK, 2)
    if compare:
        s.button(x + w - 184, y + 14, 172, "Porovnat oblast v čase")
    left, right = x + 20, x + w - 20
    split = left + (right - left) * 0.4
    s.rect(left, y + 62, split - left, 10, "url(#hatch)", LINE, 2)
    s.rect(split, y + 62, right - split, 10, ACC_LIGHT, ACC, 2)
    s.circle(left + (right - left) * pos, y + 67, 8, ACC, "#fff")
    for fx, name in [(0, str(KURIM["start"].min().year)), (0.2, "1967"), (0.4, "09/2015"), (0.7, "2021"), (1, "08/2026")]:
        s.text(left + (right - left) * fx, y + 86, name, 11, MUTED, anchor="middle")
    s.text(left + 60, y + 56, "rekonstrukce (po letech)", 10, MUTED)
    s.text(right, y + 56, "registr RÚIAN (po měsících)", 10, MUTED, anchor="end")


def point_legend(s, y):
    """Legend row of the dot symbol."""
    s.circle(928, y - 4, 3.5, "#9aa5b1", "#5f6c7b")
    s.text(948, y, "bod = budova bez polygonu", 12)


def densest(points, radius):
    """The point with the most other points around it, to centre a map on."""
    if points.empty:
        return VIEW
    xy = np.c_[points.x, points.y]
    best = xy[np.argmax([(np.abs(xy - p).max(axis=1) < radius).sum() for p in xy])]
    return (best[0], best[1])


PLAIN = ("#8795a6", "#5f6c7b")
FADED = ("#dde1e6", "#c3cad2")
NO_YEAR = ("#d3d7dd", "#8b95a1")
MATCH = ("#2563eb", "#1e3a8a")
UNSURE = ("#fcd34d", "#92600a")
REMOVED = ("#f8c4c4", "#d06a6a")


def s1():
    s = shell("S1 – Mapa s časovým posuvníkem", "Mapa", query="Kuřim", caption=False)
    valid, removed = at(KURIM, DATE), KURIM[data.removed_by(KURIM, DATE)]
    gone = set(removed.index)
    unknown = set(valid.index[valid["completion_year"].isna()])
    width, height = 900, 600
    centre, metres = VIEW, width * METRES_PER_PIXEL

    def style(r):
        if r.name in gone:
            return REMOVED
        return NO_YEAR if r.name in unknown else PLAIN

    draw_map(s, 0, 48, width, height, pd.concat([valid, removed]), style, centre, metres)
    half_height = height / width * metres / 2
    in_view = int((((valid["reference_point"].x - centre[0]).abs() <= metres / 2)
                   & ((valid["reference_point"].y - centre[1]).abs() <= half_height)).sum())
    s.rect(844, 64, 40, 72)
    s.text(864, 90, "+", 20, anchor="middle")
    s.line(850, 100, 878, 100)
    s.text(864, 124, "−", 20, anchor="middle")
    slider(s, 16, 656, 868)

    s.rect(900, 48, 300, 712, PANEL, LINE, 0)
    s.raw('<g transform="translate(0 -40)">')
    s.rect(916, 102, 268, 80, ACC_LIGHT, ACC)
    s.text(928, 122, "Zobrazeno: obec Kuřim", 13, bold=True)
    s.text(928, 142, f"{num(len(valid))} platných budov v obci", 12)
    s.text(928, 159, f"z toho {num(in_view)} ve výřezu mapy", 12)
    s.text(928, 175, "k datu 03/2019", 11, MUTED)

    s.text(916, 214, "Obarvit podle", 13, bold=True)
    s.select(916, 224, 268, "— bez obarvení —")
    s.text(916, 286, "Filtry", 13, bold=True)
    s.select(916, 296, 268, "+ přidat filtr (libovolný atribut)")
    s.text(916, 344, "žádný aktivní filtr", 11, MUTED)
    s.line(916, 362, 1184, 362)

    s.text(916, 388, "Zobrazit v mapě", 13, bold=True)
    s.check(918, 416, "Zaniklé budovy", True)
    s.check(918, 442, "Neznámý rok dokončení", True)
    s.line(916, 462, 1184, 462)

    s.text(916, 488, "Legenda", 13, bold=True)
    entries = [(PLAIN, "budova se známým rokem dokončení"), (NO_YEAR, "neznámý rok dokončení"),
               (REMOVED, "zaniklá budova")]
    for k, ((fill, stroke), name) in enumerate(entries):
        y = 516 + k * 26
        s.rect(918, y - 11, 20, 14, fill, stroke, 1)
        s.text(948, y, name, 12)
    point_legend(s, 594)
    s.raw("</g>")
    return s


def s1_compare():
    """S1 split screen: the same area at two dates, each side with its own slider."""
    s = shell("S1 – Porovnat oblast v čase", "Mapa", query="Kuřim", caption=False)
    dates = [data.FIRST_SNAPSHOT, MONTHS[-1]]
    states = [at(KURIM, d) for d in dates]
    new = set(states[1]["code"]) - set(states[0]["code"])
    lost = set(states[0]["code"]) - set(states[1]["code"])
    width, height = 449, 552
    centre, metres = VIEW, width * METRES_PER_PIXEL
    half_height = height / width * metres / 2
    in_view = []
    for i, (date, valid) in enumerate(zip(dates, states)):
        x = i * 451
        removed = KURIM[data.removed_by(KURIM, date)]
        gone = set(removed.index)
        unknown = set(valid.index[valid["completion_year"].isna()])

        def style(r, gone=gone, unknown=unknown):
            if r.name in gone:
                return REMOVED
            return NO_YEAR if r.name in unknown else PLAIN

        draw_map(s, x, 96, width, height, pd.concat([valid, removed]), style, centre, metres)
        s.rect(x + 12, 108, 150, 30)
        s.text(x + 24, 128, f"{'A' if i == 0 else 'B'} · {date:%m/%Y}", 13, bold=True)
        slider(s, x + 8, 656, 434, pos=0.4 + 0.6 * i, label=f"{date:%m/%Y}", compare=False)
        in_view.append(int((((valid["reference_point"].x - centre[0]).abs() <= metres / 2)
                            & ((valid["reference_point"].y - centre[1]).abs() <= half_height)).sum()))

    s.rect(0, 48, 900, 48, PANEL, LINE, 0)
    s.text(16, 77, "Porovnání oblasti v čase", 15, bold=True)
    s.check(430, 77, "Svázat posun a přiblížení map", True)
    s.button(720, 58, 164, "✕ Ukončit porovnání")

    s.rect(900, 48, 300, 712, PANEL, LINE, 0)
    s.raw('<g transform="translate(0 -40)">')
    s.rect(916, 102, 268, 44, ACC_LIGHT, ACC)
    s.text(928, 129, "Zobrazeno: obec Kuřim", 13, bold=True)

    s.text(916, 178, "Platné budovy", 13, bold=True)
    s.text(1090, 178, "A", 12, MUTED, anchor="end")
    s.text(1184, 178, "B", 12, MUTED, anchor="end")
    for k, (name, values) in enumerate([("v celé obci", [len(v) for v in states]), ("ve výřezu mapy", in_view)]):
        y = 204 + k * 24
        s.text(916, y, name, 12)
        s.text(1090, y, num(values[0]), 12, anchor="end")
        s.text(1184, y, num(values[1]), 12, anchor="end")
    s.text(916, 258, f"V obci jen v B: {num(len(new))} · jen v A: {num(len(lost))}", 12)
    s.line(916, 276, 1184, 276)

    s.text(916, 300, "Obarvit podle", 13, bold=True)
    s.select(916, 310, 268, "— bez obarvení —")
    s.text(916, 368, "Filtry", 13, bold=True)
    s.select(916, 378, 268, "+ přidat filtr (libovolný atribut)")
    s.text(916, 426, "Platí pro obě mapy.", 11, MUTED)
    s.line(916, 444, 1184, 444)
    s.text(916, 470, "Zobrazit v mapě", 13, bold=True)
    s.check(918, 498, "Zaniklé budovy", True)
    s.check(918, 524, "Neznámý rok dokončení", True)
    s.line(916, 544, 1184, 544)
    s.text(916, 570, "Legenda", 13, bold=True)
    entries = [(PLAIN, "budova se známým rokem dokončení"), (NO_YEAR, "neznámý rok dokončení"),
               (REMOVED, "zaniklá budova")]
    for k, ((fill, stroke), name) in enumerate(entries):
        y = 598 + k * 26
        s.rect(918, y - 11, 20, 14, fill, stroke, 1)
        s.text(948, y, name, 12)
    point_legend(s, 676)
    s.raw("</g>")
    return s


def in_window(rows, width=900, height=600):
    """Which rows lie in the shared map view of the given size."""
    point = rows["reference_point"]
    return (((point.x - VIEW[0]).abs() <= width * METRES_PER_PIXEL / 2)
            & ((point.y - VIEW[1]).abs() <= height * METRES_PER_PIXEL / 2)).to_numpy()


def s2_frame(title, filter_label, valid, style, filter_tab):
    """What both S2 views share: map, slider and the top of the sidebar with its two tabs."""
    s = shell(title, "Mapa", query="Kuřim", caption=False)
    draw_map(s, 0, 48, 900, 600, valid, style)
    s.rect(844, 64, 40, 72)
    s.text(864, 90, "+", 20, anchor="middle")
    s.line(850, 100, 878, 100)
    s.text(864, 124, "−", 20, anchor="middle")
    slider(s, 16, 656, 868)
    s.rect(900, 48, 300, 712, PANEL, LINE, 0)
    s.raw('<g transform="translate(0 -38)">')
    s.rect(916, 98, 268, 62, ACC_LIGHT, ACC)
    s.text(928, 117, "Zobrazeno: obec Kuřim", 13, bold=True)
    s.text(928, 135, f"{num(len(valid))} platných budov, {num(in_window(valid).sum())} ve výřezu", 12)
    s.text(928, 151, "k datu 03/2019", 11, MUTED)
    s.button(916, 174, 134, "Obarvení", not filter_tab, 32)
    s.button(1050, 174, 134, filter_label, filter_tab, 32)
    return s


def class_controls(s, known_text):
    """Colouring controls of the Obarvení tab."""
    s.text(916, 238, "Obarvit podle", 13, bold=True)
    s.select(916, 248, 268, "Počet podlaží")
    s.text(916, 296, known_text, 12)
    s.text(916, 326, "Rozdělení do tříd", 12, MUTED)
    s.button(916, 334, 134, "Pevné intervaly", True)
    s.button(1050, 334, 134, "Kvantily")
    s.line(916, 378, 1184, 378)


def s2_colours():
    valid = at(KURIM, DATE)
    class_of, legend = data.classes(valid, "floor_count")
    counts = class_of.value_counts()
    seen = class_of[in_window(valid)].value_counts()
    known = int(valid["floor_count"].notna().sum())
    s = s2_frame("S2 – Obarvení podle atributu", "Filtry", valid,
                 lambda r: (legend[class_of[r.name]], "#5f6c7b"), False)
    class_controls(s, f"Známý u {num(known)} z {num(len(valid))} budov ({pct(known, len(valid))} %)")
    s.text(916, 402, "Legenda", 13, bold=True)
    s.text(1112, 402, "obec", 11, MUTED, anchor="end")
    s.text(1182, 402, "výřez", 11, MUTED, anchor="end")
    for k, (name, colour) in enumerate(legend.items()):
        y = 428 + k * 24
        s.rect(918, y - 11, 20, 14, colour, "#5f6c7b", 1)
        s.text(948, y, name if name == data.UNKNOWN else f"{name} podlaží", 12)
        s.text(1112, y, num(counts.get(name, 0)), 12, MUTED, anchor="end")
        s.text(1182, y, num(seen.get(name, 0)), 12, MUTED, anchor="end")
    point_legend(s, 572)
    s.line(916, 594, 1184, 594)
    s.text(916, 620, "Zobrazit v mapě", 13, bold=True)
    s.check(918, 648, "Zaniklé budovy", False)
    s.rect(1164, 636, 20, 14, REMOVED[0], REMOVED[1], 1)
    s.raw("</g>")
    return s


def s2_filters():
    valid = at(KURIM, DATE)
    matches, dropped = data.apply_filters(valid, {"usage_type_code": {"6"}, "floor_count": (3, 40)})
    hits, unsure = set(valid.index[matches]), set(valid.index[dropped])
    window = in_window(valid)

    def style(r):
        if r.name in hits:
            return MATCH
        return UNSURE if r.name in unsure else FADED

    s = s2_frame("S2 – Filtrování", "Filtry (2)", valid, style, True)
    s.text(916, 234, "Způsob využití", 13, bold=True)
    s.text(1184, 234, "✕ odebrat", 11, MUTED, anchor="end")
    for k, (code, name) in enumerate([("14", "stavba pro administrativu"), ("6", "bytový dům"), ("7", "rodinný dům")]):
        s.check(918, 260 + k * 22, name, code == "6")
        s.text(1182, 260 + k * 22, num((valid["usage_type_code"] == code).sum()), 11, MUTED, anchor="end")
    s.text(939, 326, "… další hodnoty", 11, MUTED)
    s.text(916, 354, "a zároveň", 11, ACC, True)
    s.text(916, 376, "Počet podlaží: 3 a více", 13, bold=True)
    s.text(1184, 376, "✕ odebrat", 11, MUTED, anchor="end")
    s.line(924, 398, 1176, 398, LINE, 4)
    s.line(960, 398, 1176, 398, ACC, 4)
    s.circle(960, 398, 8, ACC, "#fff")
    s.circle(1176, 398, 8, ACC, "#fff")
    s.select(916, 418, 268, "+ přidat filtr (libovolný atribut)")
    s.line(916, 462, 1184, 462)

    s.text(916, 486, "Legenda", 13, bold=True)
    s.text(1112, 486, "obec", 11, MUTED, anchor="end")
    s.text(1182, 486, "výřez", 11, MUTED, anchor="end")
    rest = ~matches & ~dropped
    entries = [(MATCH, "odpovídá filtrům", matches), (UNSURE, "nelze určit", dropped), (FADED, "neodpovídá", rest)]
    for k, ((fill, stroke), name, mask) in enumerate(entries):
        y = 512 + k * 24
        s.rect(918, y - 11, 20, 14, fill, stroke, 1)
        s.text(948, y, name, 12)
        s.text(1112, y, num(mask.sum()), 12, MUTED, anchor="end")
        s.text(1182, y, num((mask & window).sum()), 12, MUTED, anchor="end")
    point_legend(s, 584)
    s.text(916, 618, "Nelze určit: některá hodnota chybí a známé", 10, MUTED)
    s.text(916, 631, "hodnoty filtrům neodporují.", 10, MUTED)
    s.text(916, 656, "Ostatní budovy", 12)
    s.button(916, 664, 134, "Skrýt")
    s.button(1050, 664, 134, "Ponechat šedě", True)
    s.line(916, 706, 1184, 706)
    s.check(918, 734, "Zaniklé budovy", False)
    s.rect(1164, 722, 20, 14, REMOVED[0], REMOVED[1], 1)
    s.raw("</g>")
    return s


def s2_combined():
    """The Obarvení tab while a filter is active: the outline marks a match, the fill its value."""
    valid = at(KURIM, DATE)
    matches, dropped = data.apply_filters(valid, {"usage_type_code": {"6"}})
    hits, unsure = set(valid.index[matches]), set(valid.index[dropped])
    window = in_window(valid)
    class_of, legend = data.classes(valid, "floor_count")
    legend[data.UNKNOWN] = "#ffffff"
    outline = "#111827"
    rest_colours = ("#e4e7eb", "#c8ced6")

    def style(r):
        if r.name in hits:
            return legend[class_of[r.name]], outline, 1.5
        return UNSURE if r.name in unsure else rest_colours

    s = s2_frame("S2 – Obarvení a filtry dohromady", "Filtry (1)", valid, style, False)
    def counts(y, mask, bold=False):
        s.text(1108, y, num(mask.sum()), 12, MUTED, bold, anchor="end")
        s.text(1176, y, num((mask & window).sum()), 12, MUTED, bold, anchor="end")

    def swatch(y, name, fill, stroke, width=1, x=918):
        s.rect(x, y - 11, 20, 14, fill, stroke, 1, f'stroke-width="{width}"')
        s.text(x + 30, y, name, 12)

    known = int(valid.loc[matches, "floor_count"].notna().sum())
    class_controls(s, f"Známý u {num(known)} z {num(matches.sum())} odpovídajících ({pct(known, matches.sum())} %)")
    s.text(916, 402, "Legenda", 13, bold=True)
    s.text(1108, 402, "obec", 11, MUTED, anchor="end")
    s.text(1176, 402, "výřez", 11, MUTED, anchor="end")
    s.text(916, 428, "Odpovídá filtrům", 12, bold=True)
    counts(428, matches, True)
    for k, (name, colour) in enumerate(legend.items()):
        y = 452 + k * 22
        swatch(y, "počet podlaží nevyplněn" if name == data.UNKNOWN else f"{name} podlaží", colour, outline, 1.5, 928)
        counts(y, matches & (class_of == name).to_numpy())
    s.line(916, 576, 1184, 576)
    s.text(916, 598, "Ostatní", 12, bold=True)
    for y, name, (fill, stroke), mask in [(622, "nelze určit", UNSURE, dropped),
                                          (644, "neodpovídá filtrům", rest_colours, ~matches & ~dropped)]:
        swatch(y, name, fill, stroke)
        counts(y, mask)
    point_legend(s, 666)
    s.text(916, 686, "Nelze určit: některá hodnota chybí a známé", 10, MUTED)
    s.text(916, 699, "hodnoty filtrům neodporují.", 10, MUTED)
    s.line(916, 714, 1184, 714)
    s.text(916, 740, "Zobrazit v mapě", 13, bold=True)
    s.check(918, 768, "Zaniklé budovy", False)
    s.rect(1164, 756, 20, 14, REMOVED[0], REMOVED[1], 1)
    s.raw("</g>")
    return s


MINE, THEIRS = ACC, "#f59e0b"
MATERIALS = {"zdivo (cihly, kámen)": ["1", "2", "3", "10"], "stěnové panely": ["4", "41", "42", "43"],
             "dřevo": ["6", "61", "62", "63", "64", "65", "66"], "monolit": ["11"], "jiné": ["5", "7"]}
MATERIAL_COLOURS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#a9a8a3"]
USAGE_GROUPS = [("7", "rodinný dům"), ("6", "bytový dům"), ("18", "garáž")]
GROUP_COLOURS = ["#2a78d6", "#eb6834", "#1baf7a", "#a9a8a3"]


def material_of(codes):
    """Construction material group of each code; filled in but unlisted codes are "nezjištěno"."""
    names = codes.map({code: name for name, group in MATERIALS.items() for code in group})
    return names.where(names.notna() | codes.isna(), "nezjištěno")


def share_text(count, whole):
    return f"{pct(count, whole)} % ({num(count)})"


def distribution(attr, mine, other):
    """Class names of one attribute with their counts in both areas, and the numbers of known values."""
    if attr == "construction_type_code":
        a, b = material_of(mine[attr]).dropna(), material_of(other[attr]).dropna()
        names = [*MATERIALS, "nezjištěno"]
    elif attr in data.NUMERIC:
        a, legend = data.classes(mine, attr)
        b, _ = data.classes(other, attr)
        a, b = a[a != data.UNKNOWN], b[b != data.UNKNOWN]
        names = [name for name in legend if name != data.UNKNOWN]
    else:
        a, b = (frame[attr].map(data.CODELISTS[attr]).dropna() for frame in (mine, other))
        names = list(a.value_counts().head(5).index)
        if (~a.isin(names)).any():
            a, b = (values.where(values.isin(names), data.OTHER) for values in (a, b))
            names.append(data.OTHER)
    counts = [[int((values == name).sum()) for name in names] for values in (a, b)]
    return names, counts, (len(a), len(b))


def card(s, y, height, title, note):
    s.rect(16, y, 868, height)
    s.text(32, y + 28, title, 15, bold=True)
    s.text(32, y + height - 14, note, 11, MUTED)


def legend_row(s, x, y, entries):
    for name, colour in entries:
        s.rect(x, y - 10, 11, 11, colour, colour, 1)
        s.text(x + 17, y, name, 11)
        x += len(name) * 6.2 + 40


def attribute_card(s, y, attr, mine, other=None):
    """Distribution of one attribute with its own "compare with" selector; returns the card height."""
    compared = other is not None
    names, counts, known = distribution(attr, mine, other if compared else mine)
    areas = [("Kuřim", mine), ("Brno", other)] if compared else [("", mine)]
    row = 36 if compared else 24
    height = 56 + (22 if compared else 0) + len(names) * row + (52 if compared else 34)
    notes = [f"Vyplněnost{' ' + name if name else ''}: {num(known[k])} z {num(len(frame))} budov "
             f"({pct(known[k], len(frame))} %), {num(len(frame) - known[k])} nevyplněno."
             for k, (name, frame) in enumerate(areas)]
    card(s, y, height, data.LABELS[attr], notes[-1])
    if compared:
        s.text(32, y + height - 32, notes[0], 11, MUTED)
    s.text(624, y + 27, "Porovnat s", 12, MUTED, anchor="end")
    s.select(636, y + 9, 232, "Brno" if compared else "— bez porovnání —")
    shares = [[pct(c, known[k]) for c in counts[k]] for k in range(len(areas))]
    top = max(sum(shares, []) + [1])
    first = y + 52
    if compared:
        legend_row(s, 280, y + 58, [("Kuřim", MINE), ("Brno", THEIRS)])
        first += 22
    for i, name in enumerate(names):
        yy = first + i * row
        s.text(268, yy + (19 if compared else 13), name if len(name) <= 40 else name[:39] + "…", 12, anchor="end")
        if compared:
            for k, (colour, ink) in enumerate([(MINE, MINE), (THEIRS, WARN)]):
                s.rect(280, yy + 2 + k * 15, 480 * shares[k][i] / top, 12, colour, colour, 2)
                s.text(868, yy + 12 + k * 15, share_text(counts[k][i], known[k]), 11, ink, anchor="end")
        else:
            s.rect(280, yy + 3, 480 * shares[0][i] / top, 14, MINE, MINE, 2)
            s.text(868, yy + 14, share_text(counts[0][i], known[0]), 11, MUTED, anchor="end")
    return height


def stacked_columns(s, xs, base, width, table, colours, unit):
    """Stacked columns of `table` (rows = columns of the chart), `unit` pixels per value."""
    for x, values in zip(xs, table):
        top = base
        for value, colour in zip(values, colours):
            top -= value * unit
            s.rect(x, round(top, 1), width, round(value * unit, 1), colour, "#fff", 0, 'stroke-width="0.5"')


def relation_card(s, y, valid):
    """The attribute relation chart with its X and Y selectors, drawn for one example; returns its height."""
    usages = {"rodinný dům": "7", "bytový dům": "6", "administrativa": "14", "výroba a sklad": "12", "garáž": "18"}
    materials = list(MATERIALS)
    usage = valid["usage_type_code"].map({code: name for name, code in usages.items()})
    material = material_of(valid["construction_type_code"]).where(lambda m: m.isin(materials))
    table = pd.crosstab(usage, material).reindex(index=list(usages), columns=materials, fill_value=0)
    used, in_scope = int(table.values.sum()), int(usage.notna().sum())
    height = 552
    card(s, y, height, "Druh konstrukce × způsob využití",
         "Procenta po řádcích; jen zobrazené kategorie, „nezjištěno“ je vynecháno.")

    s.text(32, y + 62, "Příklady", 12, MUTED)
    x = 100
    for name, width, active in [("Konstrukce × využití", 160, True), ("Výtah podle podlaží", 150, False),
                                ("Plocha × podlaží", 130, False)]:
        s.button(x, y + 44, width, name, active, 26)
        x += width + 8
    s.text(32, y + 104, "X", 13, bold=True)
    s.select(50, y + 86, 230, "Druh konstrukce")
    s.button(290, y + 86, 34, "⇄")
    s.text(338, y + 104, "Y", 13, bold=True)
    s.select(356, y + 86, 230, "Způsob využití")

    for i, name in enumerate(materials):
        s.text(238 + i * 140, y + 142, name, 12, anchor="middle")
    for r, name in enumerate(usages):
        top = y + 154 + r * 56
        row_total = int(table.loc[name].sum())
        s.text(158, top + 25, name, 12, anchor="end")
        s.text(158, top + 42, f"n = {num(row_total)}", 11, MUTED, anchor="end")
        for c, column in enumerate(materials):
            value = pct(table.loc[name, column], row_total)
            s.rect(168 + c * 140, top, 138, 54, SEQ[min(4, value // 20)], "#fff", 0)
            s.text(238 + c * 140, top + 32, share_text(int(table.loc[name, column]), row_total), 13, "#fff" if value >= 60 else INK, anchor="middle")

    counts = table.loc[table.sum(axis=1) > 0, table.sum(axis=0) > 0].to_numpy(dtype=float)
    expected = np.outer(counts.sum(axis=1), counts.sum(axis=0)) / counts.sum()
    cramer = np.sqrt(((counts - expected) ** 2 / expected).sum() / counts.sum() / (min(counts.shape) - 1))
    strength = "Slabý" if cramer < 0.2 else "Středně silný" if cramer < 0.4 else "Silný"
    s.text(32, y + 466, f"{strength} vztah", 14, bold=True)
    s.rect(168, y + 456, 300, 10, ACC_LIGHT, LINE)
    s.rect(168, y + 456, round(300 * cramer), 10, ACC, ACC)
    s.text(480, y + 466, f"Cramérovo V = {cramer:.2f}".replace(".", ","), 12, MUTED)
    s.text(32, y + 498, f"Vstupuje {num(used)} z {num(in_scope)} budov těchto využití; "
                        f"{pct(in_scope - used, in_scope)} % nemá použitelný druh konstrukce.", 12, bold=True)
    return height


def s3():
    s = shell("S3 – Analýza vybrané oblasti", "Analýza oblasti", caption=False)
    valid, brno = at(KURIM, DATE), at(BRNO, DATE)
    year_ago = at(KURIM, DATE - pd.DateOffset(years=1))
    total = len(valid)
    new = set(valid["code"]) - set(year_ago["code"])
    lost = set(year_ago["code"]) - set(valid["code"])
    s.text(16, 78, "Oblast", 13, bold=True)
    s.button(70, 60, 120, "Obec / část", True)
    s.button(194, 60, 116, "Celá sada")
    s.select(324, 60, 190, "Kuřim")
    s.text(884, 78, "k datu 03/2019", 12, MUTED, anchor="end")

    def basis(column):
        return f"vyplněno v {num(valid[column].notna().sum())} z {num(total)}"

    def delta(now, before, unit=""):
        change = round(now - before)
        return "beze změny" if change == 0 else f"{'▲' if change > 0 else '▼'} {num(abs(change))}{unit} za rok"

    cards = [
        ("Počet budov", num(total), delta(total, len(year_ago)), ""),
        ("Ø zastavěná plocha", f"{num(valid['built_up_area'].mean())} m²",
         delta(valid["built_up_area"].mean(), year_ago["built_up_area"].mean(), " m²"), basis("built_up_area")),
        ("Medián podlaží", f"{valid['floor_count'].median():.0f}",
         delta(valid["floor_count"].median(), year_ago["floor_count"].median()), basis("floor_count")),
        ("Bytů celkem", num(valid["unit_count"].sum()),
         delta(valid["unit_count"].sum(), year_ago["unit_count"].sum()), basis("unit_count")),
        ("Nové / zaniklé", f"+ {len(new)} / − {len(lost)}", f"čistě {len(new) - len(lost):+d}", "za posledních 12 měsíců"),
    ]
    for i, (name, value, change, note) in enumerate(cards):
        x = 16 + i * 175
        s.rect(x, 102, 168, 106)
        s.text(x + 12, 124, name, 12, MUTED)
        s.text(x + 12, 156, value, 24, bold=True)
        s.text(x + 12, 177, change, 12)
        s.text(x + 12, 197, note, 11, MUTED)

    contents = []

    def heading(y, title):
        s.text(16, y + 22, title, 17, bold=True)
        contents.append((title, []))
        return y + 36

    def entry(title):
        contents[-1][1].append(title)

    y = heading(224, "Rozdělení atributů")
    for attr in ["usage_type_code", "building_type_code", "construction_type_code", "floor_count", "unit_count",
                 "built_up_area", "completion_year", "heating_type_code", "elevator_code", "water_connection_code",
                 "sewage_connection_code", "gas_connection_code"]:
        entry(data.LABELS[attr])
        y += attribute_card(s, y, attr, valid, brno if attr == "usage_type_code" else None) + 12

    y = heading(y + 8, "Výstavba v čase")

    # completions per year, split by usage
    entry("Vývoj typů využití")
    years = list(range(2001, 2019))
    group = valid["usage_type_code"].map(dict(USAGE_GROUPS)).fillna(data.OTHER)
    group_names = [name for _, name in USAGE_GROUPS] + [data.OTHER]
    table = pd.crosstab(valid["completion_year"], group).reindex(index=years, columns=group_names, fill_value=0)
    card(s, y, 340, "Vývoj v čase – typy využití",
         f"Budovy platné k vybranému datu podle roku dokončení; rok je {basis('completion_year')} budov.")
    legend_row(s, 32, y + 54, zip(group_names, GROUP_COLOURS))
    xs = [44 + i * 46 for i in range(len(years))]
    unit = 195 / max(table.sum(axis=1).max(), 1)
    stacked_columns(s, xs, y + 286, 32, table.to_numpy(), GROUP_COLOURS, unit)
    for x, year, value in zip(xs, years, table.sum(axis=1)):
        s.text(x + 16, round(y + 280 - value * unit, 1), str(value), 10, anchor="middle")
        s.text(x + 16, y + 302, str(year), 10, MUTED, anchor="middle")
    y += 352

    # construction material shares by completion period
    entry("Konstrukce podle období")
    edges = [0, 1920, 1946, 1961, 1971, 1981, 1991, 2001, 2011, 3000]
    periods = ["do 1919", "1920–45", "1946–60", "1961–70", "1971–80", "1981–90", "1991–2000", "2001–10", "od 2011"]
    period = pd.cut(valid["completion_year"].astype("Float64").astype(float), edges, right=False, labels=periods)
    material_names = [*MATERIALS, "nezjištěno"]
    counts = pd.crosstab(period, material_of(valid["construction_type_code"])).reindex(
        index=periods, columns=material_names, fill_value=0)
    sizes = counts.sum(axis=1)
    shares = counts.div(sizes.replace(0, 1), axis=0) * 100
    card(s, y, 360, "Druh konstrukce podle období dokončení",
         f"Podíly v procentech; vstupuje {num(sizes.sum())} z {num(total)} budov s oběma údaji. n = počet budov v období.")
    legend_row(s, 32, y + 54, zip(material_names, MATERIAL_COLOURS))
    xs = [48 + i * 92 for i in range(len(periods))]
    stacked_columns(s, xs, y + 292, 70, shares.to_numpy(), MATERIAL_COLOURS, 2.2)
    for x, name, size, row, amounts in zip(xs, periods, sizes, shares.to_numpy(), counts.to_numpy()):
        below = 0
        for k, (share, amount) in enumerate(zip(row, amounts)):
            middle = y + 292 - (below + share / 2) * 2.2
            below += share
            if share >= 12:
                ink = "#fff" if k == 0 else INK
                s.text(x + 35, round(middle - 2, 1), f"{share:.0f} %", 11, ink, anchor="middle")
                s.text(x + 35, round(middle + 11, 1), f"({num(amount)})", 10, ink, anchor="middle")
        s.text(x + 35, y + 308, name, 11, MUTED, anchor="middle")
        s.text(x + 35, y + 324, f"n = {num(size)}", 10, MUTED, anchor="middle")
    y += 372

    # all completions per year as a line
    entry("Tempo výstavby")
    totals = table.sum(axis=1).to_numpy()
    card(s, y, 300, "Tempo výstavby podle roku dokončení",
         "Počet dokončených budov za rok (budovy platné k vybranému datu).")
    unit = 185 / max(totals.max(), 1)
    xs = [60 + i * 46 for i in range(len(years))]
    ys = [round(y + 246 - value * unit, 1) for value in totals]
    s.line(44, y + 246, 860, y + 246)
    s.raw(f'<polyline points="{" ".join(f"{a},{b}" for a, b in zip(xs, ys))}" fill="none" '
          f'stroke="{ACC}" stroke-width="2.5"/>')
    for x, top, year, value in zip(xs, ys, years, totals):
        s.circle(x, top, 3.5, ACC, "#fff")
        s.text(x, round(top - 9, 1), str(value), 10, anchor="middle")
        s.text(x, y + 264, str(year), 10, MUTED, anchor="middle")
    y += 312

    y = heading(y + 8, "Vztahy mezi atributy")
    entry("Dva atributy proti sobě")
    y += relation_card(s, y, valid) + 12

    y = heading(y + 8, "Úplnost dat")
    entry("Úplnost atributů")
    height = 56 + len(data.LABELS) * 24 + 20
    card(s, y, height, "Úplnost atributů v oblasti", f"Podíl z {num(total)} budov se známou hodnotou.")
    for i, (attr, label) in enumerate(data.LABELS.items()):
        yy, share = y + 46 + i * 24, pct(valid[attr].notna().sum(), total)
        s.text(268, yy + 12, label, 12, anchor="end")
        s.rect(280, yy + 2, 480, 13, MAP, MAP, 2)
        s.rect(280, yy + 2, 4.8 * share, 13, ACC, ACC, 2)
        s.text(868, yy + 13, share_text(int(valid[attr].notna().sum()), total), 11, MUTED, anchor="end")
    y += height + 12
    s.height = y + 20

    # list of contents; it stays in place while the charts scroll
    s.rect(900, 48, 300, s.height - 48, PANEL, LINE, 0)
    s.text(920, 80, "Obsah", 14, bold=True)
    line = 110
    for title, entries in contents:
        s.text(920, line, title, 13, bold=True)
        line += 22
        for name in entries:
            s.text(934, line, name, 12, ACC)
            line += 21
        line += 12
    return s


def s5():
    s = shell("S5 – Vyhledání, detail a historie budovy", "Mapa")
    versions = KURIM[KURIM["code"] == BUILDING]
    # opening a building selects its last version; the map, slider and attributes follow the selection
    selected = len(versions) - 1
    version = versions.iloc[selected]
    house = version["house_numbers"][0]
    moment = version["valid_from"]
    s.rect(850, 10, 220, 28, "#fff", ACC, extra='stroke-width="2"')
    s.text(860, 29, f"Kuřim {house}|", 12)
    spot = version["reference_point"]
    draw_map(s, 0, 48, 600, 590, at(KURIM, moment),
             lambda r: ("#f59e0b", INK) if r["code"] == BUILDING else PLAIN)
    px = 300 + (spot.x - VIEW[0]) / METRES_PER_PIXEL
    py = 48 + 590 / 2 - (spot.y - VIEW[1]) / METRES_PER_PIXEL
    s.circle(round(px), round(py), 14, "none", "#f59e0b")
    label_x = min(max(px - 70, 8), 452)
    s.rect(round(label_x), round(py) + 18, 140, 26, PANEL, INK)
    s.text(round(label_x) + 70, round(py) + 35, f"č.p. {house}, Kuřim", 12, anchor="middle")
    fraction = 0.4 + 0.6 * ((moment - data.FIRST_SNAPSHOT) / (MONTHS[-1] - data.FIRST_SNAPSHOT))
    slider(s, 16, 648, 568, pos=fraction, label=f"{moment:%m/%Y}")

    s.rect(600, 48, 600, 712, PANEL, LINE, 0)
    s.text(620, 80, f"Budova č.p. {house}, Kuřim", 18, bold=True)
    state = " · zaniklá" if versions.iloc[-1]["end_reason"] == "removed" else ""
    s.text(620, 100, f"kód stavebního objektu v RÚIAN: {BUILDING}{state}", 12, MUTED)
    s.text(1180, 80, "✕", 16, MUTED, anchor="end")
    shown = ["usage_type_code", "building_type_code", "construction_type_code", "floor_count", "unit_count",
             "built_up_area", "completion_year", "heating_type_code", "elevator_code", "sewage_connection_code"]
    short = {"building_type_code": "Typ objektu", "built_up_area": "Zast. plocha"}
    known = sum(bool(pd.notna(version[a])) for a in shown)
    until = "dosud" if pd.isna(version["valid_to"]) else f"{version['valid_to']:%m/%Y}"
    s.text(620, 134, f"Atributy budovy v období: {moment:%m/%Y} - {until} (známo {known} z {len(shown)})", 14, bold=True)
    for i, attr in enumerate(shown):
        x, y = 620 + (i % 2) * 285, 162 + (i // 2) * 26
        value = data.value_text(attr, version[attr])
        s.text(x, y, short.get(attr, data.LABELS[attr]), 12, MUTED)
        s.text(x + 118, y, value if len(value) <= 25 else value[:24] + "…", 12, MUTED if value == data.UNKNOWN else INK)

    s.text(620, 314, "Historie verzí", 14, bold=True)
    columns = {"Platí od": ("Platí od", 628), "Platí do": ("Platí do", 710), "Způsob využití": ("Využití", 794),
               "Počet podlaží": ("Podlaží", 946), "Počet bytů": ("Byty", 1024), "Rok dokončení": ("Dokončeno", 1082)}
    history = data.history(KURIM, BUILDING)
    s.rect(620, 326, 560, 28, MAP, LINE, 0)
    for heading, x in columns.values():
        s.text(x, 345, heading, 12, bold=True)
    for r, (_, row) in enumerate(history.iterrows()):
        y = 354 + r * 34
        s.rect(620, y, 560, 34, ACC_LIGHT if r == selected else PANEL, LINE, 0)
        for name, (_, x) in columns.items():
            value = row[name]
            s.text(x, y + 22, value.removeprefix("● "), 12)
    bottom = 354 + len(history) * 34
    s.text(620, bottom + 22, "Klik na řádek vybere verzi a přesune posuvník.", 11, MUTED)
    return s


def changes(df):
    """Register changes since the first snapshot: new buildings, removals and new usage or floor count."""
    previous = df.groupby("code")[["usage_type_code", "floor_count"]].shift()
    first = ~df.duplicated("code")
    events = []

    def add(rows, kind, column="valid_from"):
        events.append(pd.DataFrame({"date": df.loc[rows, column], "kind": kind, "row": df.index[rows]}))

    add(first & (df["valid_from"] > data.FIRST_SNAPSHOT), "new")
    add(df["end_reason"] == "removed", "removed", "valid_to")
    for column, kind in [("usage_type_code", "usage"), ("floor_count", "floors")]:
        differs = (df[column] != previous[column]).fillna(False).astype(bool)
        add(~first & differs & df[column].notna() & previous[column].notna(), kind)
    return pd.concat(events, ignore_index=True), previous


def s6_frame(title, view):
    """Header, view switch and period selection shared by the S6 views."""
    s = shell(title, "Změny", query="Kuřim", caption=False)
    for i, name in enumerate(["Rozdíl v mapě", "Ohniska růstu"]):
        s.button(16 + i * 134, 60, 128, name, i == view)
    for x, word, month in [(440, "Od", f"{PERIOD[0]:%m/%Y}"), (610, "do", f"{PERIOD[1]:%m/%Y}")]:
        s.text(x, 79, word, 13, bold=True)
        s.rect(x + 28, 60, 128, 28, PANEL, ACC)
        s.text(x + 40, 79, month, 13)
        s.rect(x + 132, 67, 15, 14, PANEL, INK, 2)
        s.line(x + 132, 71, x + 147, 71, INK, 2)
    return s


def monthly_timeline(s, events):
    """New and removed buildings by month, with the selected period highlighted."""
    s.rect(16, 552, 784, 184)
    s.text(30, 576, "Časová osa oblasti – nové a zaniklé stavby po měsících", 14, bold=True)
    # events after a missing snapshot are dated on day 2-3, so they are grouped by month
    monthly = events.assign(month=events["date"].dt.to_period("M").dt.to_timestamp()).groupby(["month", "kind"]).size()
    ups = [int(monthly.get((m, "new"), 0)) for m in MONTHS]
    downs = [int(monthly.get((m, "removed"), 0)) for m in MONTHS]
    step = 750 / len(MONTHS)
    left = 32 + step * MONTHS.get_loc(PERIOD[0])
    right = 32 + step * (MONTHS.get_loc(PERIOD[1]) + 1)
    s.rect(left, 588, right - left, 120, ACC_LIGHT, ACC, 0)
    unit = 66 / max(ups + downs + [1])
    for i, (up, down) in enumerate(zip(ups, downs)):
        x = 32 + i * step
        s.rect(x, 668 - up * unit, step - 1.5, up * unit, "#2f9e44", "none", 0)
        s.rect(x, 669, step - 1.5, min(down * unit, 36), "#c92a2a", "none", 0)
    peak = int(np.argmax(ups))
    s.text(min(32 + peak * step + 8, 640), 600, f"{MONTHS[peak]:%m/%Y}: {ups[peak]} nových", 11, WARN)
    for year in [2016, 2018, 2021, 2024, 2026]:
        s.text(32 + step * MONTHS.get_loc(pd.Timestamp(year, 1, 1)), 724, str(year), 10, MUTED, anchor="middle")


def s6():
    s = s6_frame("S6 – Co a kde se měnilo (návrh)", 0)
    events, previous = changes(KURIM)
    period = events[events["date"].between(*PERIOD)]
    codes = {kind: set(KURIM.loc[group["row"], "code"]) for kind, group in period.groupby("kind")}
    new, removed = codes.get("new", set()), codes.get("removed", set())
    changed = (codes.get("usage", set()) | codes.get("floors", set())) - new - removed
    rows = pd.concat([at(KURIM, PERIOD[1]), KURIM[KURIM["code"].isin(removed) & (KURIM["end_reason"] == "removed")]])

    def style(r):
        if r["code"] in removed:
            return ("url(#hatch)", "#c92a2a")
        if r["code"] in new:
            return ("#2f9e44", "#1e6b2e")
        if r["code"] in changed:
            return ("#f59e0b", "#92600a")
        return FADED

    draw_map(s, 16, 100, 784, 440, rows, style)
    s.rect(28, 112, 160, 84)
    for i, (c, edge, name) in enumerate([("#2f9e44", "#1e6b2e", "nové v registru"),
                                         ("url(#hatch)", "#c92a2a", "zaniklé stavby"),
                                         ("#f59e0b", "#92600a", "změněné stavby")]):
        s.rect(40, 124 + i * 23, 16, 13, c, edge, 2)
        s.text(66, 135 + i * 23, name, 12)

    s.rect(812, 60, 372, 480)
    s.text(826, 86, "Seznam změn", 14, bold=True)
    usage_changes = period[period["kind"] == "usage"]
    s.text(826, 108, f"{len(new)} nových · {len(removed)} zaniklých · {len(usage_changes)} změn využití", 12)

    def use(code):
        text = data.value_text("usage_type_code", code)
        return text if len(text) <= 20 else text[:19] + "…"

    latest = period.sort_values(["date", "row"], ascending=False)
    picked = latest.groupby("kind", sort=False).head(2).sort_values("date", ascending=False).head(6)
    for i, event in enumerate(picked.itertuples()):
        row, before = KURIM.loc[event.row], previous.loc[event.row]
        if event.kind == "new":
            what = f"Nová – {use(row['usage_type_code'])}"
        elif event.kind == "removed":
            what = f"Zaniklá – {use(row['usage_type_code'])}"
        elif event.kind == "usage":
            what = f"Využití: {use(before['usage_type_code'])} → {use(row['usage_type_code'])}"
        else:
            what = f"Podlaží: {before['floor_count']:.0f} → {row['floor_count']:.0f}"
        numbers = row["house_numbers"]
        where = f"č.p./č.ev. {numbers[0]}" if numbers is not None and len(numbers) else f"kód {row['code']}"
        y = 124 + i * 62
        s.rect(826, y, 344, 54)
        s.text(838, y + 22, what, 11, bold=True)
        s.text(838, y + 42, f"{event.date:%m/%Y} · {where}", 11, MUTED)
        s.text(1158, y + 32, "›", 18, MUTED, anchor="end")

    monthly_timeline(s, events)

    s.rect(812, 552, 372, 184)
    s.text(826, 576, "Nejčastější změny využití", 14, bold=True)
    pairs = pd.Series([(use(previous.loc[i, "usage_type_code"]), use(KURIM.loc[i, "usage_type_code"]))
                       for i in usage_changes["row"]], dtype=object).value_counts().head(3)
    for i, ((before, after), count) in enumerate(pairs.items()):
        y = 610 + i * 36
        s.text(962, y + 4, before, 10, anchor="end")
        s.line(968, y, 1032, y, SEQ[4 - i], max(2, round(18 * count / pairs.iloc[0])))
        s.text(1038, y + 4, after, 10)
        s.text(1000, y + 20, str(count), 10, MUTED, anchor="middle")
    s.text(826, 724, f"{len(usage_changes)} změn využití v období", 11, MUTED)
    return s


HOTSPOT_CLASSES = [(1, "1", "#d3f9d8"), (2, "2–4", "#8ce99a"), (5, "5–9", "#40c057"), (10, "10 a více", "#2b8a3e")]


def hexagon_of(x, y, radius):
    """Axial coordinates of the pointy-topped hexagon of the given radius that holds each point."""
    q, r = (np.sqrt(3) / 3 * x - y / 3) / radius, (2 / 3 * y) / radius
    cube = np.c_[q, r, -q - r]
    rounded = np.round(cube)
    worst = np.abs(rounded - cube).argmax(axis=1)
    for axis in range(3):
        wrong = worst == axis
        rounded[wrong, axis] = -np.delete(rounded[wrong], axis, axis=1).sum(axis=1)
    return rounded[:, :2].astype(int)


def s6_hotspots():
    """Where buildings new in the register appeared in the period, counted in a hexagonal grid."""
    s = s6_frame("S6 – Ohniska růstu (návrh)", 1)
    events, _ = changes(KURIM)
    period = events[events["date"].between(*PERIOD)]
    new = KURIM.loc[period.loc[period["kind"] == "new", "row"]].drop_duplicates("code")
    new = new[new["reference_point"].notna()]
    valid = at(KURIM, PERIOD[1])

    radius = 150
    spot = new["reference_point"]
    cells = hexagon_of(spot.x.to_numpy(), spot.y.to_numpy(), radius)
    map_x, map_y, width, height = 16, 100, 784, 440
    hex_x = radius * np.sqrt(3) * (cells[:, 0] + cells[:, 1] / 2)
    hex_y = radius * 1.5 * cells[:, 1]
    x0, x1, y0, y1 = hex_x.min(), hex_x.max(), hex_y.min(), hex_y.max()
    centre = ((x0 + x1) / 2, (y0 + y1) / 2)
    metres = max(x1 - x0 + 3 * radius, (y1 - y0 + 3 * radius) * width / height)
    scale = width / metres
    draw_map(s, map_x, map_y, width, height, valid, lambda r: ("#c3cad2", "#c3cad2"), centre, metres, 500)

    new = new.assign(q=cells[:, 0], r=cells[:, 1])
    counts = new.groupby(["q", "r"]).size().sort_values(ascending=False, kind="stable")
    ranked = list(counts.index[:5])
    s.raw(f'<clipPath id="hexes"><rect x="{map_x}" y="{map_y}" width="{width}" height="{height}"/></clipPath>'
          '<g clip-path="url(#hexes)">')
    for (q, r), count in counts.items():
        cx = map_x + width / 2 + (radius * np.sqrt(3) * (q + r / 2) - centre[0]) * scale
        cy = map_y + height / 2 - (radius * 1.5 * r - centre[1]) * scale
        corners = " ".join(f"{cx + radius * scale * np.cos(a):.1f},{cy + radius * scale * np.sin(a):.1f}"
                           for a in np.radians(range(30, 390, 60)))
        colour = [c for low, _, c in HOTSPOT_CLASSES if count >= low][-1]
        s.raw(f'<polygon points="{corners}" fill="{colour}" fill-opacity="0.82" stroke="#2b8a3e"/>')
        if radius * scale >= 9:
            s.text(round(cx, 1), round(cy + 4, 1), str(count), 11, "#fff" if count >= 10 else INK, True, "middle")
    s.raw("</g>")

    s.rect(28, 112, 184, 128)
    s.text(40, 132, "Nové stavby v buňce", 12, bold=True)
    for i, (_, name, colour) in enumerate(HOTSPOT_CLASSES):
        s.rect(40, 144 + i * 23, 16, 13, colour, "#2b8a3e", 2)
        s.text(66, 155 + i * 23, name, 12)

    s.rect(812, 60, 372, 480)
    s.text(826, 86, "Největší ohniska", 14, bold=True)
    s.text(826, 108, f"{num(len(new))} nových v registru v období", 12)
    for i, key in enumerate(ranked):
        inside = new[(new["q"] == key[0]) & (new["r"] == key[1])]
        usage = inside["usage_type_code"].map(data.CODELISTS["usage_type_code"]).value_counts()
        y = 124 + i * 62
        s.rect(826, y, 344, 54)
        noun = "nová stavba" if len(inside) == 1 else "nové stavby" if len(inside) < 5 else "nových staveb"
        s.text(838, y + 22, f"{i + 1}. {len(inside)} {noun}", 12, bold=True)
        if len(usage):
            name = usage.index[0] if len(usage.index[0]) <= 28 else usage.index[0][:27] + "…"
            s.text(838, y + 42, f"nejčastěji: {name} ({usage.iloc[0]})", 11, MUTED)
        s.text(1158, y + 32, "›", 18, MUTED, anchor="end")
    s.text(826, 456, "Klik na ohnisko přiblíží mapu.", 11, MUTED)

    monthly_timeline(s, events)

    # the same map, one year after another
    s.rect(812, 552, 372, 184)
    s.text(826, 576, "Animace po letech", 14, bold=True)
    s.button(826, 596, 34, "▶")
    s.button(866, 596, 34, "‹")
    s.button(904, 596, 34, "›")
    s.text(952, 615, f"{PERIOD[0]:%Y} – {PERIOD[1]:%Y}", 13, bold=True)
    s.text(826, 656, "Přehrávání posouvá období po jednom roce;", 12)
    s.text(826, 674, "mapa a seznam se přepočítají.", 12)
    return s


def s7():
    s = shell("S7 – Předvolby, sdílení a export (návrh)", "Mapa")
    s.text(16, 82, "Předvolby", 16, bold=True)
    latest = KURIM[KURIM["valid_to"].isna()]
    presets = [
        ("Panelové domy 1970–1989", "Bytové domy z panelů",
         (latest["usage_type_code"] == "6") & latest["construction_type_code"].isin(["4", "41", "42", "43"])
         & latest["completion_year"].between(1970, 1989)),
        ("Nové rodinné domy od 2015", "Kde přibývaly rodinné domy",
         (latest["usage_type_code"] == "7") & (latest["completion_year"] >= 2015)),
        ("Administrativní budovy", "Jen administrativa", latest["usage_type_code"] == "14"),
    ]
    for i, (name, description, mask) in enumerate(presets):
        mask = mask.fillna(False).astype(bool)
        hits = set(latest.index[mask])
        y = 100 + i * 214
        s.rect(16, y, 360, 200, PANEL, ACC if i == 0 else LINE)
        points = latest.loc[mask, "reference_point"]
        centre = densest(points, 200)
        draw_map(s, 28, y + 12, 336, 112, latest,
                 lambda r, hits=hits: (SEQ[4], SEQ[4]) if r.name in hits else FADED, centre, 600)
        s.text(30, y + 148, name, 14, bold=True)
        s.text(30, y + 168, f"{description} ({len(hits)} budov v obci)", 12, MUTED)
        s.text(30, y + 188, "Otevřít ›", 12, ACC, True)

    draw_map(s, 392, 48, 808, 690, latest, lambda r: ("#9aa5b1", "#7b8794"))
    s.rect(392, 48, 808, 690, "#1f2933", "none", 0, 'opacity="0.45"')
    s.rect(560, 150, 480, 460)
    s.text(584, 186, "Sdílet / exportovat pohled", 17, bold=True)
    s.text(1016, 186, "✕", 16, MUTED, anchor="end")
    s.text(584, 224, "Trvalý odkaz", 13, bold=True)
    s.rect(584, 234, 336, 28, MAP)
    s.text(594, 252, "…/mapa?datum=2019-03&obec=…&barva=podlazi", 12, MUTED)
    s.button(928, 234, 88, "Kopírovat", True)
    s.text(584, 290, "Obsahuje: datum, oblast, filtry, barevný atribut.", 11, MUTED)
    s.line(584, 312, 1016, 312)
    s.text(584, 340, "Export", 13, bold=True)
    s.check(588, 372, "Mapa (PNG)", True)
    s.check(588, 400, "Aktuální graf (PNG)", False)
    s.check(588, 428, "Vyfiltrované budovy (CSV)", True)
    s.check(588, 456, "Agregovaná tabulka (CSV)", False)
    s.rect(584, 482, 432, 44, "#fff7ed", WARN)
    s.text(596, 509, "Export obsahuje počet vstupních i chybějících hodnot.", 12)
    s.button(884, 556, 132, "Stáhnout", True, 34)
    return s


OUTPUT.mkdir(parents=True, exist_ok=True)
for name, make, title in [
    ("s1_mapa_posuvnik", s1, "S1"), ("s1_porovnani_v_case", s1_compare, "S1"), ("s2_obarveni", s2_colours, "S2"), ("s2_filtry", s2_filters, "S2"), ("s2_kombinace", s2_combined, "S2"), ("s3_analyza_oblasti", s3, "S3"),
    ("s5_detail_budovy", s5, "S5"), ("s6_zmeny", s6, "S6"), ("s6_ohniska", s6_hotspots, "S6"), ("s7_sdileni", s7, "S7"),
]:
    make().save(OUTPUT / f"{name}.svg", title)
    print(name)
