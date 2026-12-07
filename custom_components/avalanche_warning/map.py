"""Gefahrenkarte als SVG zeichnen: alle Kleinregionen eines Warndienstes, gefärbt nach Stufe.

Ohne Home-Assistant-Importe und ohne externe Bibliotheken.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
import hashlib
from html import escape
import math
from typing import Any

from .bulletin import Bulletin, danger_text, describe_level, format_bound, problem_parts
from .const import DANGER_LEVELS, LABELS, STABILITIES
from .geo import _is_current, _polygons
from .profiles import SnowProfile

# Farben der europäischen Gefahrenstufenskala
LEVEL_COLORS: dict[int | None, str] = {
    None: "#c9ccd1",
    0: "#f4f4f4",
    1: "#ccff66",
    2: "#ffff00",
    3: "#ff9900",
    4: "#ff0000",
    5: "#a00000",
}
_DARK_FILLS = {4, 5}

WIDTH = 800
PADDING = 16
HEADER = 58
LEGEND = 40
MIN_STEP = 0.6  # Punkte, die näher beieinander liegen, werden weggelassen (in Pixel)
# Grenzen für die Karte mit Hintergrund: Abweichung höchstens rund 15 m
SHAPE_TOLERANCE = 0.00014


def _ring_area_centroid(ring: list[tuple[float, float]]) -> tuple[float, float, float]:
    """Fläche und Schwerpunkt eines Rings (Gaußsche Trapezformel)."""
    area = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1], strict=True):
        cross = x0 * y1 - x1 * y0
        area += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(area) < 1e-9:
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        return 0.0, sum(xs) / len(xs), sum(ys) / len(ys)
    return abs(area) / 2, cx / (3 * area), cy / (3 * area)


def _label_point(ring: list[tuple[float, float]]) -> tuple[float, float, float]:
    """Fläche und ein Punkt im Inneren des Rings für die Beschriftung.

    Liegt der Schwerpunkt außerhalb (gebogene Regionen), wird die Mitte des
    breitesten Stücks auf seiner Höhe genommen.
    """
    area, cx, cy = _ring_area_centroid(ring)
    crossings = sorted(
        x0 + (cy - y0) * (x1 - x0) / (y1 - y0)
        for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1], strict=True)
        if (y0 > cy) != (y1 > cy)
    )
    spans = list(zip(crossings[::2], crossings[1::2], strict=False))
    if spans and not any(left <= cx <= right for left, right in spans):
        left, right = max(spans, key=lambda span: span[1] - span[0])
        cx = (left + right) / 2
    return area, cx, cy


def _thin(ring: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Sehr dicht liegende Punkte entfernen, damit das Bild klein bleibt."""
    kept = [ring[0]]
    for point in ring[1:]:
        if math.hypot(point[0] - kept[-1][0], point[1] - kept[-1][1]) >= MIN_STEP:
            kept.append(point)
    return kept if len(kept) >= 3 else ring


def render_map(
    features: list[dict[str, Any]],
    levels: dict[str, int | None],
    *,
    highlight: str | None,
    title: str,
    subtitle: str | None,
    lang: str,
    today: date,
    names: dict[str, str] | None = None,
    decorations: bool = True,
) -> str | None:
    """Die Karte als SVG-Text; None, wenn es keine Regionsgrenzen gibt.

    Mit `decorations=False` entsteht nur die Karte ohne Titel, Legende, Hintergrund
    und Umrandung – so verwendet sie die interaktive Dashboard-Karte.
    """
    regions: list[tuple[str, list[list[list[list[float]]]]]] = []
    lats: list[float] = []
    lons: list[float] = []
    for feature in features:
        properties = feature.get("properties") or {}
        region_id = properties.get("id")
        if not region_id or not _is_current(properties, today):
            continue
        polygons = [p for p in _polygons(feature.get("geometry") or {}) if p and p[0]]
        if not polygons:
            continue
        regions.append((region_id, polygons))
        for polygon in polygons:
            lons.extend(point[0] for point in polygon[0])
            lats.extend(point[1] for point in polygon[0])
    if not regions:
        return None

    lat_min, lat_max, lon_min, lon_max = min(lats), max(lats), min(lons), max(lons)
    # Längengrade stauchen, damit die Karte nicht verzerrt ist
    squeeze = math.cos(math.radians((lat_min + lat_max) / 2))
    span_x = max((lon_max - lon_min) * squeeze, 1e-6)
    span_y = max(lat_max - lat_min, 1e-6)
    padding = PADDING if decorations else 4
    top = HEADER if decorations else padding
    scale = (WIDTH - 2 * padding) / span_x
    map_height = span_y * scale
    height = round(top + map_height + (LEGEND + PADDING if decorations else padding))

    def project(point: list[float]) -> tuple[float, float]:
        return (
            padding + (point[0] - lon_min) * squeeze * scale,
            top + (lat_max - point[1]) * scale,
        )

    shapes: list[str] = []
    labels: list[str] = []
    outline = ""
    for region_id, polygons in regions:
        level = levels.get(region_id)
        path: list[str] = []
        best = (-1.0, 0.0, 0.0)
        for polygon in polygons:
            for index, raw_ring in enumerate(polygon):
                ring = _thin([project(point) for point in raw_ring])
                if len(ring) < 3:
                    continue
                path.append(
                    "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in ring) + "Z"
                )
                if index == 0:
                    area, cx, cy = _label_point(ring)
                    if area > best[0]:
                        best = (area, cx, cy)
        if not path:
            continue
        d = "".join(path)
        tooltip = (names or {}).get(region_id) or region_id
        shapes.append(
            f'<path data-region="{escape(region_id, quote=True)}" d="{d}" '
            f'fill="{LEVEL_COLORS.get(level, LEVEL_COLORS[None])}">'
            f"<title>{escape(tooltip)}</title></path>"
        )
        if region_id == highlight and decorations:
            outline = (
                f'<path d="{d}" fill="none" stroke="#111" stroke-width="3.5" '
                'stroke-linejoin="round"/>'
            )
        # Die Zahl nur zeigen, wenn die Region groß genug dafür ist
        if level and best[0] > 500:
            color = "#fff" if level in _DARK_FILLS else "#111"
            labels.append(
                f'<text x="{best[1]:.1f}" y="{best[2] + 5:.1f}" fill="{color}">{level}</text>'
            )

    style = (
        "<style>.t{font-size:19px;font-weight:600;fill:#111}.s{font-size:13px;fill:#444}"
        ".l text{font-size:13px;fill:#222}"
        ".n text{font-size:14px;font-weight:700;text-anchor:middle;pointer-events:none}</style>"
    )
    body = (
        '<g class="r" stroke="#555" stroke-width="0.7" stroke-linejoin="round" '
        f'fill-rule="evenodd">{"".join(shapes)}</g>'
        f"{outline}"
        f'<g class="n">{"".join(labels)}</g>'
    )
    opening = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" '
        'font-family="system-ui,Segoe UI,Roboto,sans-serif"'
    )
    if not decorations:
        return f"{opening}>{style}{body}</svg>"

    danger = LABELS[lang]["danger"]
    level_names = {value: name for name, value in DANGER_LEVELS.items()}
    legend: list[str] = []
    x = float(PADDING)
    legend_y = HEADER + map_height + 14
    for level in (1, 2, 3, 4, 5):
        text = f"{level} {danger[level_names[level]]}"
        legend.append(
            f'<rect x="{x:.0f}" y="{legend_y:.0f}" width="18" height="18" rx="3" '
            f'fill="{LEVEL_COLORS[level]}" stroke="#555" stroke-width="0.6"/>'
            f'<text x="{x + 24:.0f}" y="{legend_y + 14:.0f}">{escape(text)}</text>'
        )
        x += 24 + 8.2 * len(text) + 18

    header = f'<text x="{PADDING}" y="27" class="t">{escape(title)}</text>'
    if subtitle:
        header += f'<text x="{PADDING}" y="47" class="s">{escape(subtitle)}</text>'

    return (
        f'{opening} width="{WIDTH}" height="{height}">{style}'
        f'<rect width="{WIDTH}" height="{height}" rx="12" fill="#fafaf8"/>'
        f"{header}{body}"
        f'<g class="l">{"".join(legend)}</g>'
        "</svg>"
    )


def _simplify(points: list[tuple[float, float]], tolerance: float) -> list[tuple[float, float]]:
    """Linie nach Douglas-Peucker ausdünnen (ohne Rekursion)."""
    if len(points) < 3:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        (x0, y0), (x1, y1) = points[first], points[last]
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        worst, index = 0.0, -1
        for i in range(first + 1, last):
            px, py = points[i]
            if length:
                distance = abs(dy * (px - x0) - dx * (py - y0)) / length
            else:
                distance = math.hypot(px - x0, py - y0)
            if distance > worst:
                worst, index = distance, i
        if worst > tolerance:
            keep[index] = True
            stack.append((first, index))
            stack.append((index, last))
    return [point for point, kept in zip(points, keep, strict=True) if kept]


def _simplify_ring(ring: list[tuple[float, float]], tolerance: float) -> list[tuple[float, float]]:
    """Einen geschlossenen Ring ausdünnen; das Ergebnis ist offen (ohne Wiederholung)."""
    if len(ring) > 1 and ring[0] == ring[-1]:
        ring = ring[:-1]
    if len(ring) < 4:
        return ring
    x0, y0 = ring[0]
    far = max(range(len(ring)), key=lambda i: math.hypot(ring[i][0] - x0, ring[i][1] - y0))
    half = _simplify(ring[: far + 1], tolerance)
    other = _simplify(ring[far:] + ring[:1], tolerance)
    result = half[:-1] + other[:-1]
    return result if len(result) >= 3 else ring


def region_shapes(features: list[dict[str, Any]], today: date) -> dict[str, dict[str, Any]]:
    """Grenzen aller gültigen Kleinregionen für eine Karte mit Hintergrund.

    Je Region: `polygons` (Liste von Polygonen, je Polygon eine Liste von Ringen aus
    [Breite, Länge]) und `label`, ein Punkt im Inneren der größten Teilfläche.
    """
    shapes: dict[str, dict[str, Any]] = {}
    for feature in features:
        properties = feature.get("properties") or {}
        region_id = properties.get("id")
        if not region_id or not _is_current(properties, today):
            continue
        polygons: list[list[list[list[float]]]] = []
        best = (-1.0, 0.0, 0.0)
        for polygon in _polygons(feature.get("geometry") or {}):
            if not polygon or not polygon[0]:
                continue
            squeeze = math.cos(math.radians(polygon[0][0][1]))
            rings: list[list[list[float]]] = []
            for index, raw_ring in enumerate(polygon):
                flat = [(point[0] * squeeze, point[1]) for point in raw_ring]
                ring = _simplify_ring(flat, SHAPE_TOLERANCE)
                if len(ring) < 3:
                    continue
                if index == 0:
                    area, cx, cy = _label_point(ring)
                    if area > best[0]:
                        best = (area, cx / squeeze, cy)
                rings.append([[round(y, 5), round(x / squeeze, 5)] for x, y in ring])
            if rings:
                polygons.append(rings)
        if polygons:
            shapes[region_id] = {
                "polygons": polygons,
                "label": [round(best[2], 5), round(best[1], 5)],
            }
    return shapes


def _bulletin_key(bulletin: Bulletin) -> str:
    return "|".join(
        str(part)
        for part in (bulletin.bulletin_id, bulletin.published, bulletin.valid_from)
    )


def map_revision(
    regions: dict[str, Bulletin | None],
    expired: frozenset[str],
    profiles: tuple[SnowProfile, ...] = (),
) -> str:
    """Kurzer Fingerabdruck: ändert sich mit jedem Bericht und jedem Schneeprofil der Karte."""
    parts = [
        f"{region_id}={_bulletin_key(bulletin) if bulletin else '-'}"
        f"{'!' if region_id in expired else ''}"
        for region_id, bulletin in sorted(regions.items())
    ]
    parts.extend(
        sorted(f"{p.profile_id}@{p.last_edit}:{p.stability}" for p in profiles)
    )
    return hashlib.sha1("\n".join(parts).encode()).hexdigest()[:12]


def _elevation_split(bulletin: Bulletin, lang: str) -> dict[str, Any]:
    """Stufen oberhalb und unterhalb der Höhengrenze, falls sie sich unterscheiden."""
    bound = bulletin.elevation_bound
    above, below = bulletin.level("above"), bulletin.level("below")
    if bound is None or above is None or below is None or above == below:
        return {}
    return {"level_above": above, "level_below": below, "bound": format_bound(bound, lang)}


def map_payload(
    features: list[dict[str, Any]],
    regions: dict[str, Bulletin | None],
    expired: frozenset[str],
    *,
    names: dict[str, str],
    selected: str,
    lang: str,
    today: date,
    time_format: Callable[[datetime], str],
    shapes: dict[str, dict[str, Any]] | None = None,
    profiles: tuple[SnowProfile, ...] = (),
) -> dict[str, Any] | None:
    """Alles, was die interaktive Dashboard-Karte braucht: Karte und Berichte je Region.

    Regionen mit demselben Bericht teilen sich einen Eintrag in `bulletins`. `shapes`
    sind die Grenzen für die Karte mit Hintergrund, `profiles` die Schneeprofile.
    """
    levels = {rid: (b.level() if b else None) for rid, b in regions.items()}
    svg = render_map(
        features,
        levels,
        highlight=None,
        title="",
        subtitle=None,
        lang=lang,
        today=today,
        names=names,
        decorations=False,
    )
    if svg is None:
        return None

    labels = LABELS[lang]
    bulletins: dict[str, dict[str, Any]] = {}
    region_info: dict[str, dict[str, Any]] = {}
    for region_id, bulletin in regions.items():
        name = (bulletin.region_name if bulletin else None) or names.get(region_id) or region_id
        info: dict[str, Any] = {"name": name.strip(), "level": levels[region_id]}
        if bulletin:
            key = hashlib.sha1(
                f"{_bulletin_key(bulletin)}|{region_id in expired}".encode()
            ).hexdigest()[:10]
            info["bulletin"] = key
            if key not in bulletins:
                bulletins[key] = {
                    "level": bulletin.level(),
                    "rating": danger_text(bulletin.level(), lang),
                    # Für das Berg-Symbol: Stufe oberhalb/unterhalb der Höhengrenze
                    **_elevation_split(bulletin, lang),
                    "description": describe_level(bulletin, lang),
                    "headline": bulletin.headline,
                    "problems": [
                        dict(zip(("name", "detail"), problem_parts(problem, lang), strict=True))
                        for problem in bulletin.problems
                    ],
                    "assessment": bulletin.assessment,
                    "snowpack": bulletin.snowpack,
                    "weather": bulletin.weather,
                    "tendency": labels["tendency"].get(bulletin.tendency or "", bulletin.tendency),
                    "tendency_text": bulletin.tendency_text,
                    "valid_until": time_format(bulletin.valid_until)
                    if bulletin.valid_until
                    else None,
                    "expired": region_id in expired,
                    "source": bulletin.provider_name,
                    "url": bulletin.provider_url,
                }
        region_info[region_id] = info

    stability = labels["profile_stability"]
    aspects = labels["aspect"]
    profile_info = [
        {
            "id": profile.profile_id,
            "lat": round(profile.latitude, 5),
            "lon": round(profile.longitude, 5),
            "region": profile.region_id,
            "location": profile.location,
            "date": time_format(profile.moment),
            "elevation": profile.elevation,
            "aspect": aspects.get(profile.aspect or "", profile.aspect),
            "slope": profile.slope,
            "snow_height": profile.snow_height,
            "stability": profile.stability,
            "tests": list(profile.tests),
            "image": profile.image_url(lang),
        }
        for profile in profiles
    ]

    return {
        "svg": svg,
        "shapes": {rid: shape for rid, shape in (shapes or {}).items() if rid in regions},
        "profiles": profile_info,
        "stability_names": dict(stability),
        "stability_colors": dict(STABILITIES),
        "regions": region_info,
        "bulletins": bulletins,
        "selected": selected,
        "language": lang,
        "colors": {str(level): color for level, color in LEVEL_COLORS.items() if level is not None},
        "no_rating_color": LEVEL_COLORS[None],
        "danger_names": {
            str(value): labels["danger"][name] for name, value in DANGER_LEVELS.items() if value
        },
    }
