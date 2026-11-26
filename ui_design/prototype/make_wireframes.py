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


def shell(title, tab, search=True, caption=True):
    s = Svg()
    s.rect(0, 0, W, 48, INK, INK, 0)
    s.text(16, 30, "Vývoj zástavby", 16, "#fff", True)
    for i, name in enumerate(["Mapa", "Analýza oblasti", "Vztahy", "Změny"]):
        x = 310 + i * 120
        if name == tab:
            s.rect(x, 10, 112, 28, ACC, ACC)
        s.text(x + 56, 29, name, 13, "#fff", anchor="middle")
    if search:
        s.rect(850, 10, 220, 28, "#fff", "#fff")
        s.text(860, 29, "Hledat adresu, číslo, kód…", 12, MUTED)
    s.button(1082, 10, 104, "Sdílet / export")
    if caption:
        s.text(W - 12, H - 6, f"{title} · drátěný model · data RÚIAN, obec Kuřim", 11, MUTED, anchor="end")
    return s


def draw_map(s, x, y, w, h, rows, style, centre=VIEW, metres=None):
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
    bar = 100 * scale
    s.line(x + w - 16 - bar, y + h - 10, x + w - 16, y + h - 10, INK, 2)
    s.text(x + w - 16 - bar / 2, y + h - 16, "100 m", 10, anchor="middle")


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
    s = shell("S1 – Mapa s časovým posuvníkem", "Mapa", search=False, caption=False)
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
    s.rect(916, 62, 268, 30, PANEL, ACC)
    s.text(928, 82, "Kuřim", 13)
    s.text(1172, 82, "✕", 12, MUTED, anchor="end")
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
    return s


def s1_compare():
    """S1 split screen: the same area at two dates, each side with its own slider."""
    s = shell("S1 – Porovnat oblast v čase", "Mapa", search=False, caption=False)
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
    s.rect(916, 62, 268, 30, PANEL, ACC)
    s.text(928, 82, "Kuřim", 13)
    s.text(1172, 82, "✕", 12, MUTED, anchor="end")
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
    return s


def in_window(rows, width=900, height=600):
    """Which rows lie in the shared map view of the given size."""
    point = rows["reference_point"]
    return (((point.x - VIEW[0]).abs() <= width * METRES_PER_PIXEL / 2)
            & ((point.y - VIEW[1]).abs() <= height * METRES_PER_PIXEL / 2)).to_numpy()


def s2_frame(title, filter_label, valid, style, filter_tab):
    """What both S2 views share: map, slider and the top of the sidebar with its two tabs."""
    s = shell(title, "Mapa", search=False, caption=False)
    draw_map(s, 0, 48, 900, 600, valid, style)
    s.rect(844, 64, 40, 72)
    s.text(864, 90, "+", 20, anchor="middle")
    s.line(850, 100, 878, 100)
    s.text(864, 124, "−", 20, anchor="middle")
    slider(s, 16, 656, 868)
    s.rect(900, 48, 300, 712, PANEL, LINE, 0)
    s.rect(916, 60, 268, 30, PANEL, ACC)
    s.text(928, 80, "Kuřim", 13)
    s.text(1172, 80, "✕", 12, MUTED, anchor="end")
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
    # the sidebar is longer than the screen and is scrolled in the app
    s.height = 810
    s.rect(900, H - 2, 300, s.height - H + 2, PANEL, PANEL, 0)
    s.line(900, H - 2, 900, s.height)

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
    return s


def bars(s, x, y, w, labels, values, compare=None, row=26):
    top = max(values + (compare or []) + [1])
    for i, (name, v) in enumerate(zip(labels, values)):
        yy = y + i * row
        s.text(x + 112, yy + 12, name, 12, anchor="end")
        s.rect(x + 120, yy, (w - 165) * v / top, 10 if compare else 16, ACC, ACC, 2)
        if compare:
            s.rect(x + 120, yy + 11, (w - 165) * compare[i] / top, 7, "#f59e0b", "#f59e0b", 2)
        s.text(x + w, yy + 12, f"{v} %", 11, MUTED, anchor="end")


def s3():
    s = shell("S3 – Analýza vybrané oblasti", "Analýza oblasti")
    valid, brno = at(KURIM, DATE), at(BRNO, DATE)
    year_ago = at(KURIM, DATE - pd.DateOffset(years=1))
    total = len(valid)
    new = set(valid["code"]) - set(year_ago["code"])
    lost = set(year_ago["code"]) - set(valid["code"])
    s.text(16, 78, "Oblast", 13, bold=True)
    s.button(70, 60, 120, "Obec / část", True)
    s.button(194, 60, 116, "Celá sada")
    s.button(314, 60, 130, "Výřez (návrh)")
    s.select(454, 60, 190, "Kuřim")
    s.text(664, 78, "Porovnat s", 13, bold=True)
    s.select(750, 60, 190, "Brno")
    s.text(1184, 78, "k datu 03/2019", 12, MUTED, anchor="end")

    def basis(column):
        return f"z {num(valid[column].notna().sum())} z {num(total)}"

    def delta(now, before, unit=""):
        change = round(now - before)
        return "beze změny" if change == 0 else f"{'▲' if change > 0 else '▼'} {num(abs(change))}{unit} za rok"

    cards = [
        ("Počet budov", num(total), delta(total, len(year_ago)), f"ze všech {num(total)}"),
        ("Ø zastavěná plocha", f"{num(valid['built_up_area'].mean())} m²",
         delta(valid["built_up_area"].mean(), year_ago["built_up_area"].mean(), " m²"), basis("built_up_area")),
        ("Medián podlaží", f"{valid['floor_count'].median():.0f}",
         delta(valid["floor_count"].median(), year_ago["floor_count"].median()), basis("floor_count")),
        ("Bytů celkem", num(valid["unit_count"].sum()),
         delta(valid["unit_count"].sum(), year_ago["unit_count"].sum()), basis("unit_count")),
        ("Nové / zaniklé", f"{len(new)} / {len(lost)}", f"čistě {len(new) - len(lost):+d}", "za posledních 12 měsíců"),
    ]
    for i, (name, value, change, note) in enumerate(cards):
        x = 16 + i * 236
        s.rect(x, 100, 224, 106)
        s.text(x + 12, 122, name, 12, MUTED)
        s.text(x + 12, 154, value, 24, bold=True)
        s.text(x + 12, 175, change, 12)
        s.text(x + 12, 195, note, 11, MUTED)

    s.rect(16, 220, 580, 262)
    s.text(30, 244, "Rychlost výstavby – nové budovy za rok", 14, bold=True)
    s.button(360, 228, 110, "Dokončeno", True, 24)
    s.button(474, 228, 108, "Zapsáno", False, 24)
    years = list(range(2009, 2019))
    built = [int((valid["completion_year"] == year).sum()) for year in years]
    unit = 165 / max(built + [1])
    for i, (year, value) in enumerate(zip(years, built)):
        x = 46 + i * 54
        s.rect(x, 444 - value * unit, 32, value * unit, ACC, ACC, 2)
        s.text(x + 16, 438 - value * unit, str(value), 10, anchor="middle")
        s.text(x + 16, 462, str(year), 10, MUTED, anchor="middle")
    slope, offset = np.polyfit(range(len(built)), built, 1)
    s.line(62, 444 - offset * unit, 62 + 9 * 54, 444 - (offset + 9 * slope) * unit, WARN, 2, 'stroke-dasharray="6 4"')

    s.rect(608, 220, 576, 262)
    s.text(622, 244, "Graf atributu", 14, bold=True)
    s.select(730, 228, 200, "Způsob využití")
    s.rect(946, 233, 10, 10, ACC, ACC, 1)
    s.text(961, 243, "Kuřim", 11)
    s.rect(1016, 233, 10, 10, "#f59e0b", "#f59e0b", 1)
    s.text(1031, 243, "Brno", 11)
    names = {"7": "rodinný dům", "18": "garáž", "6": "bytový dům", "12": "výroba a sklad", "14": "administrativa"}

    def shares(frame):
        known = frame["usage_type_code"].dropna()
        values = [pct((known == code).sum(), len(known)) for code in names]
        return values + [max(0, 100 - sum(values))], len(known)

    mine, mine_known = shares(valid)
    other, other_known = shares(brno)
    bars(s, 622, 270, 540, [*names.values(), "ostatní"], mine, other, 29)
    s.text(622, 468, f"Vstupuje {num(mine_known)} z {num(total)} budov, {num(total - mine_known)} nevyplněno "
                     f"(Brno: úplnost {pct(other_known, len(brno))} %). Čísla vpravo = Kuřim.", 11, MUTED)

    s.rect(16, 496, 384, 240)
    s.text(30, 520, "Věková struktura (dekáda dokončení)", 14, bold=True)
    decades = list(range(1930, 2020, 10))
    ages = [int(valid["completion_year"].between(d, d + 9).sum()) for d in decades]
    for i, (decade, value) in enumerate(zip(decades, ages)):
        x = 36 + i * 39
        height = 135 * value / max(ages + [1])
        s.rect(x, 690 - height, 30, height, SEQ[3], SEQ[3], 1)
        s.text(x + 15, 684 - height, str(value), 10, anchor="middle")
        s.text(x + 15, 706, str(decade), 10, MUTED, anchor="middle")
    s.text(30, 726, f"{basis('completion_year')} budov; graf od roku 1930", 11, MUTED)

    s.rect(412, 496, 384, 240)
    s.text(426, 520, "Vývoj v čase – typy využití", 14, bold=True)
    dates = [pd.Timestamp(year, 1, 1) for year in range(2016, 2027)]
    series = np.array([[(at(KURIM, d)["usage_type_code"] == code).sum() for d in dates] for code in ["7", "18", "6"]])
    stacked = np.vstack([np.zeros(len(dates)), series.cumsum(axis=0)])
    scale = 140 / stacked[-1].max()
    xs = [430 + i * 35 for i in range(len(dates))]
    for i, (colour, name) in enumerate(zip([SEQ[4], SEQ[2], SEQ[1]], ["rodinný dům", "garáž", "bytový dům"])):
        upper = [f"{x},{700 - v * scale:.1f}" for x, v in zip(xs, stacked[i + 1])]
        lower = [f"{x},{700 - v * scale:.1f}" for x, v in zip(xs, stacked[i])]
        s.raw(f'<polygon points="{" ".join(upper + lower[::-1])}" fill="{colour}"/>')
        s.rect(430 + i * 112, 532, 10, 10, colour, colour, 1)
        s.text(445 + i * 112, 542, name, 11)
    s.text(430, 716, "2016", 10, MUTED)
    s.text(780, 716, "2026", 10, MUTED, anchor="end")

    s.rect(808, 496, 376, 240)
    s.text(822, 520, "Úplnost atributů v oblasti", 14, bold=True)
    columns = {"využití": "usage_type_code", "podlaží": "floor_count", "dokončení": "completion_year",
               "konstrukce": "construction_type_code", "plocha": "built_up_area", "výtah": "elevator_code"}
    bars(s, 822, 540, 346, list(columns), [pct(valid[c].notna().sum(), total) for c in columns.values()], row=30)
    return s


def s4():
    s = shell("S4 – Vztahy mezi atributy", "Vztahy")
    valid = at(KURIM, DATE)
    s.text(16, 78, "X", 13, bold=True)
    s.select(34, 60, 230, "Druh konstrukce")
    s.button(274, 60, 34, "⇄")
    s.text(320, 78, "Y", 13, bold=True)
    s.select(338, 60, 230, "Způsob využití")
    s.chip(590, 63, "oblast: Kuřim")
    s.chip(710, 63, "datum: 03/2019")
    s.rect(16, 104, 770, 560)
    s.text(30, 130, "Druh konstrukce × způsob využití", 15, bold=True)
    s.button(560, 114, 104, "Heatmapa", True, 26)
    s.button(668, 114, 104, "100% sloupce", False, 26)
    materials = {"cihly a kámen": ["1", "2", "3", "10"], "panely": ["4", "41", "42", "43"], "monolit": ["11"],
                 "dřevo": ["6", "61", "62", "63", "64", "65", "66"], "jiné": ["5", "7"]}
    usages = {"rodinný dům": "7", "bytový dům": "6", "administrativa": "14", "výroba a sklad": "12", "garáž": "18"}
    material = valid["construction_type_code"].map({c: name for name, codes in materials.items() for c in codes})
    usage = valid["usage_type_code"].map({code: name for name, code in usages.items()})
    table = pd.crosstab(usage, material).reindex(index=list(usages), columns=list(materials), fill_value=0)
    for i, name in enumerate(materials):
        s.text(214 + i * 114, 170, name, 12, anchor="middle")
    for r, name in enumerate(usages):
        y = 182 + r * 84
        row_total = int(table.loc[name].sum())
        s.text(148, y + 40, name, 12, anchor="end")
        s.text(148, y + 58, f"n = {num(row_total)}", 11, MUTED, anchor="end")
        for c, column in enumerate(materials):
            value = pct(table.loc[name, column], row_total)
            shade = SEQ[min(4, value // 20)]
            s.rect(158 + c * 114, y, 112, 82, shade, "#fff", 0)
            s.text(214 + c * 114, y + 46, f"{value} %", 14, "#fff" if value >= 60 else INK, anchor="middle")
    used = int(table.values.sum())
    in_scope = int(usage.notna().sum())
    s.text(30, 624, "Procenta po řádcích; jen zobrazené kategorie, kódy „nezjištěno“ jsou vynechané.", 11, MUTED)
    s.text(30, 646, f"Vstupuje {num(used)} z {num(in_scope)} budov těchto využití · {pct(in_scope - used, in_scope)} % "
                    "nemá použitelný druh konstrukce", 12, bold=True)

    counts = table.loc[table.sum(axis=1) > 0, table.sum(axis=0) > 0].to_numpy(dtype=float)
    expected = np.outer(counts.sum(axis=1), counts.sum(axis=0)) / counts.sum()
    cramer = np.sqrt(((counts - expected) ** 2 / expected).sum() / counts.sum() / (min(counts.shape) - 1))
    strength = "Slabý" if cramer < 0.2 else "Středně silný" if cramer < 0.4 else "Silný"
    s.rect(800, 104, 384, 150)
    s.text(814, 130, "Síla vztahu", 14, bold=True)
    s.text(814, 164, f"Cramérovo V = {cramer:.2f}".replace(".", ","), 20, bold=True)
    s.rect(814, 178, 356, 10, ACC_LIGHT, LINE)
    s.rect(814, 178, round(356 * cramer), 10, ACC, ACC)
    s.text(814, 212, f"{strength} vztah mezi druhem konstrukce", 12)
    s.text(814, 230, "a způsobem využití.", 12)

    s.rect(800, 268, 384, 396)
    s.text(814, 294, "Jiný příklad: výtah podle podlaží", 14, bold=True)
    s.text(814, 314, "podíl budov s výtahem (n = počet budov)", 11, MUTED)
    known = valid[valid["elevator_code"].isin(["1", "2"]) & (valid["floor_count"] >= 1).fillna(False)]
    floors = known["floor_count"].astype(int).clip(upper=6)
    for i, label in enumerate(["1", "2", "3", "4", "5", "6+"]):
        group = known[floors == i + 1]
        value = pct((group["elevator_code"] == "1").sum(), len(group))
        x = 824 + i * 58
        s.rect(x, 576 - value * 2.2, 40, value * 2.2, ACC, ACC, 2)
        s.text(x + 20, 568 - value * 2.2, f"{value} %", 10, anchor="middle")
        s.text(x + 20, 594, label, 11, MUTED, anchor="middle")
        s.text(x + 20, 612, f"n={len(group)}", 10, MUTED, anchor="middle")
    s.text(814, 646, f"Vstupuje {num(len(known))} z {num(len(valid))} budov", 11, MUTED)
    s.text(16, 700, "Typ grafu se zvolí podle atributů: kategorie × kategorie → heatmapa, číslo × kategorie → boxplot, číslo × číslo → 2D hustota.", 12, MUTED)
    return s


def s5():
    s = shell("S5 – Vyhledání, detail a historie budovy", "Mapa")
    versions = KURIM[KURIM["code"] == BUILDING]
    current = versions.iloc[-1]
    house = current["house_numbers"][0]
    moment = versions.iloc[1]["valid_from"]
    s.rect(850, 10, 220, 28, "#fff", ACC, extra='stroke-width="2"')
    s.text(860, 29, f"Kuřim {house}|", 12)
    spot = current["reference_point"]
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
    state = "zaniklá" if current["end_reason"] == "removed" else "platná (nezanikla)"
    s.text(620, 100, f"kód {BUILDING} · {state}", 12, MUTED)
    s.text(1180, 80, "✕", 16, MUTED, anchor="end")
    shown = ["usage_type_code", "building_type_code", "construction_type_code", "floor_count", "unit_count",
             "built_up_area", "completion_year", "heating_type_code", "elevator_code", "sewage_connection_code"]
    short = {"building_type_code": "Typ objektu", "built_up_area": "Zast. plocha"}
    known = sum(bool(pd.notna(current[a])) for a in shown)
    s.text(620, 134, f"Aktuální atributy (známo {known} z {len(shown)})", 14, bold=True)
    for i, attr in enumerate(shown):
        x, y = 620 + (i % 2) * 285, 162 + (i // 2) * 26
        value = data.value_text(attr, current[attr])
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
        s.rect(620, y, 560, 34, ACC_LIGHT if r == 1 else PANEL, LINE, 0)
        for name, (_, x) in columns.items():
            value = row[name]
            if value.startswith("● "):
                value = value[2:]
                s.rect(x - 4, y + 7, len(value) * 6.6 + 10, 21, "#fde68a", "#fde68a", 3)
            s.text(x, y + 22, value, 12)
    bottom = 354 + len(history) * 34
    s.text(620, bottom + 22, "Žlutě: změna oproti předchozí verzi. Klik na řádek přesune posuvník.", 11, MUTED)
    s.button(620, bottom + 34, 220, "Zobrazit na mapě v tomto čase", True)

    s.text(620, 568, "Vývoj číselných atributů", 14, bold=True)
    changed_numbers = [a for a in ["floor_count", "unit_count"] if versions[a].nunique() > 1]
    for i, attr in enumerate(changed_numbers):
        values = [float(v) for v in versions[attr].dropna()]
        x, top, step = 620 + i * 290, max(values) or 1, 250 / len(values)
        path = " ".join(f"{k * step:.0f},{44 - 34 * v / top:.0f} {(k + 1) * step:.0f},{44 - 34 * v / top:.0f}"
                        for k, v in enumerate(values))
        s.text(x, 592, f"{data.LABELS[attr]} {values[0]:.0f} → {values[-1]:.0f}", 12)
        s.raw(f'<polyline transform="translate({x},600)" points="{path}" fill="none" stroke="{ACC}" stroke-width="2"/>')
    s.rect(620, 668, 560, 54, "#fff7ed", WARN)
    s.text(634, 690, "Změny jsou známé jen od 09/2015.", 12, WARN, True)
    s.text(634, 710, "Budova mohla existovat dříve – viz datum dokončení.", 12)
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


def s6():
    s = shell("S6 – Co a kde se měnilo (návrh)", "Změny")
    events, previous = changes(KURIM)
    period = events[events["date"].between(*PERIOD)]
    for i, name in enumerate(["Rozdíl v mapě", "Ohniska růstu", "Změny využití"]):
        s.button(16 + i * 134, 60, 128, name, i == 0)
    s.chip(440, 63, "Kuřim")
    s.chip(520, 63, "01/2018 – 12/2020")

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
    for i, (c, name) in enumerate([("#2f9e44", "nová v registru"), ("url(#hatch)", "zaniklá"), ("#f59e0b", "změněná")]):
        s.rect(40, 124 + i * 23, 16, 13, c, LINE, 2)
        s.text(66, 135 + i * 23, name, 12)

    s.rect(812, 60, 372, 480)
    s.text(826, 86, "Seznam změn", 14, bold=True)
    usage_changes = period[period["kind"] == "usage"]
    s.text(826, 108, f"{len(new)} nových · {len(removed)} zaniklých · {len(usage_changes)} změn využití", 12)
    s.text(826, 126, "změny: jen se známou hodnotou před i po", 11, MUTED)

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
        y = 140 + i * 62
        s.rect(826, y, 344, 54)
        s.text(838, y + 22, what, 11, bold=True)
        s.text(838, y + 42, f"{event.date:%m/%Y} · {where}", 11, MUTED)
        s.text(1158, y + 32, "›", 18, MUTED, anchor="end")

    s.rect(16, 552, 784, 184)
    s.text(30, 576, "Časová osa oblasti – nové a zaniklé po měsících", 14, bold=True)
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

    s.rect(812, 552, 372, 184)
    s.text(826, 576, "Náhled: nejčastější změny využití", 14, bold=True)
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
    ("s4_vztahy", s4, "S4"), ("s5_detail_budovy", s5, "S5"), ("s6_zmeny", s6, "S6"), ("s7_sdileni", s7, "S7"),
]:
    make().save(OUTPUT / f"{name}.svg", title)
    print(name)
