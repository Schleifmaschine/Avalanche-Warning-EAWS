"""Lawinenberichte im Format CAAMLv6 (JSON) lesen und aufbereiten.

Bewusst ohne Home-Assistant-Importe, damit sich das Modul allein testen lässt.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
import html
import re
from typing import Any

from .const import ASPECT_ORDER, DANGER_LEVELS, LABELS

_BREAK = re.compile(r"<\s*br\s*/?\s*>|</\s*(?:p|li|h\d)\s*>", re.IGNORECASE)
_TAG = re.compile(r"<[^>]+>")
_BLANKS = re.compile(r"\n{3,}")


def clean_text(value: Any) -> str | None:
    """HTML-Reste aus den Berichtstexten entfernen."""
    if not isinstance(value, str):
        return None
    # Erst die Entitäten auflösen, dann die Tags entfernen: sonst würde aus
    # "&lt;img&gt;" nach dem Entfernen ein echtes Tag
    text = _TAG.sub("", _BREAK.sub("\n", html.unescape(value))).replace("\r", "")
    text = "\n".join(line.strip() for line in text.split("\n"))
    return _BLANKS.sub("\n\n", text).strip() or None


def _time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _bound(value: Any) -> int | str | None:
    """Höhengrenze: Meter als Zahl oder "treeline"."""
    if value in (None, ""):
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return str(value)


def _text_block(block: Any) -> tuple[str | None, str | None]:
    """(Schlagzeile, Text) eines CAAML-Textblocks."""
    if not isinstance(block, dict):
        return None, None
    return clean_text(block.get("highlights")), clean_text(block.get("comment"))


@dataclass
class Rating:
    """Eine Gefahrenstufe, ggf. nur für einen Höhenbereich oder eine Tageshälfte."""

    value: str
    lower: int | str | None = None  # gilt oberhalb dieser Höhe
    upper: int | str | None = None  # gilt unterhalb dieser Höhe
    period: str = "all_day"

    @property
    def level(self) -> int | None:
        return DANGER_LEVELS.get(self.value)


@dataclass
class Problem:
    """Ein Lawinenproblem."""

    type: str
    aspects: list[str] = field(default_factory=list)
    lower: int | str | None = None
    upper: int | str | None = None
    frequency: str | None = None
    size: int | None = None
    stability: str | None = None
    period: str = "all_day"
    comment: str | None = None


@dataclass
class Bulletin:
    """Der Bericht für eine Kleinregion."""

    region_id: str
    region_name: str | None
    bulletin_id: str | None
    lang: str | None
    published: datetime | None
    valid_from: datetime | None
    valid_until: datetime | None
    ratings: list[Rating] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)
    headline: str | None = None
    assessment: str | None = None
    snowpack: str | None = None
    weather: str | None = None
    travel_advisory: str | None = None
    tendency: str | None = None
    tendency_text: str | None = None
    general_headline: str | None = None
    provider_name: str | None = None
    provider_url: str | None = None
    unscheduled: bool = False

    # --- Gefahrenstufen -------------------------------------------------

    def level(self, band: str | None = None, period: str | None = None) -> int | None:
        """Höchste Gefahrenstufe, optional je Höhenband ("above"/"below") und Tageshälfte."""
        levels = []
        for rating in self.ratings:
            if period and rating.period not in ("all_day", period):
                continue
            only_above = rating.lower is not None and rating.upper is None
            only_below = rating.upper is not None and rating.lower is None
            if (band == "above" and only_below) or (band == "below" and only_above):
                continue
            if rating.level is not None:
                levels.append(rating.level)
        return max(levels) if levels else None

    @property
    def rating(self) -> str | None:
        """CAAML-Name der höchsten Gefahrenstufe (z. B. "considerable")."""
        level = self.level()
        if level is None:
            return "no_rating" if self.ratings else None
        return next(name for name, value in DANGER_LEVELS.items() if value == level)

    @property
    def elevation_bound(self) -> int | str | None:
        """Höhengrenze zwischen den beiden Gefahrenstufen (m oder "treeline")."""
        for rating in self.ratings:
            if rating.lower is not None and rating.upper is None:
                return rating.lower
            if rating.upper is not None and rating.lower is None:
                return rating.upper
        return None

    @property
    def has_daytime_change(self) -> bool:
        """Unterscheidet der Bericht zwischen Vormittag und Nachmittag?"""
        return any(r.period != "all_day" for r in self.ratings) and self.level(
            period="earlier"
        ) != self.level(period="later")

    def is_valid(self, now: datetime) -> bool:
        return bool(
            self.valid_from and self.valid_until and self.valid_from <= now < self.valid_until
        )

    @property
    def main_date(self) -> str | None:
        """Der Tag, für den der Bericht hauptsächlich gilt (Ende der Gültigkeit)."""
        return self.valid_until.date().isoformat() if self.valid_until else None


def _region_matches(candidate: str, region_id: str) -> int:
    """0 = passt nicht, 2 = exakt, 1 = Bericht gilt für eine über-/untergeordnete Region."""
    if candidate == region_id:
        return 2
    if region_id.startswith(candidate + "-") or candidate.startswith(region_id + "-"):
        return 1
    return 0


def parse_bulletins(payload: Any, region_id: str) -> list[Bulletin]:
    """Alle Berichte einer Datei, die für die Kleinregion gelten (beste Treffer zuerst)."""
    if not isinstance(payload, dict):
        return []
    general = None
    albina = (payload.get("customData") or {}).get("ALBINA")
    if isinstance(albina, dict):
        general = clean_text(albina.get("generalHeadline"))

    found: list[tuple[int, Bulletin]] = []
    for raw in payload.get("bulletins") or []:
        if not isinstance(raw, dict):
            continue
        best, name = 0, None
        for region in raw.get("regions") or []:
            score = _region_matches(str(region.get("regionID", "")), region_id)
            if score > best:
                best, name = score, region.get("name")
        if not best:
            continue
        found.append((best, _parse_one(raw, region_id, name if best == 2 else None, general)))
    found.sort(key=lambda item: item[0], reverse=True)
    return [bulletin for _, bulletin in found]


def _parse_one(
    raw: dict[str, Any], region_id: str, name: str | None, general: str | None
) -> Bulletin:
    valid = raw.get("validTime") or {}
    source = (raw.get("source") or {}).get("provider") or {}

    ratings = []
    for item in raw.get("dangerRatings") or []:
        elevation = item.get("elevation") or {}
        ratings.append(
            Rating(
                value=str(item.get("mainValue") or "no_rating"),
                lower=_bound(elevation.get("lowerBound")),
                upper=_bound(elevation.get("upperBound")),
                period=item.get("validTimePeriod") or "all_day",
            )
        )

    problems = []
    for item in raw.get("avalancheProblems") or []:
        elevation = item.get("elevation") or {}
        aspects = [a for a in ASPECT_ORDER if a in (item.get("aspects") or [])]
        size = item.get("avalancheSize")
        problems.append(
            Problem(
                type=str(item.get("problemType") or ""),
                aspects=aspects,
                lower=_bound(elevation.get("lowerBound")),
                upper=_bound(elevation.get("upperBound")),
                frequency=item.get("frequency"),
                size=int(size) if isinstance(size, (int, float)) else None,
                stability=item.get("snowpackStability"),
                period=item.get("validTimePeriod") or "all_day",
                comment=clean_text(item.get("comment")),
            )
        )

    headline, assessment = _text_block(raw.get("avalancheActivity"))
    snow_headline, snowpack = _text_block(raw.get("snowpackStructure"))
    weather = _join(
        _join(*_text_block(raw.get("weatherReview"))),
        _join(*_text_block(raw.get("weatherForecast"))),
    )
    tendency_type = None
    tendency_parts: list[str | None] = []
    for item in raw.get("tendency") or []:
        if not isinstance(item, dict):
            continue
        tendency_type = tendency_type or item.get("tendencyType")
        tendency_parts.extend(_text_block(item))

    return Bulletin(
        region_id=region_id,
        region_name=clean_text(name),
        bulletin_id=raw.get("bulletinID"),
        lang=raw.get("lang"),
        published=_time(raw.get("publicationTime")),
        valid_from=_time(valid.get("startTime")),
        valid_until=_time(valid.get("endTime")),
        ratings=ratings,
        problems=problems,
        headline=headline or clean_text(raw.get("highlights")) or general,
        assessment=assessment,
        snowpack=_join(snow_headline, snowpack),
        weather=weather,
        travel_advisory=_join(*_text_block(raw.get("travelAdvisory"))),
        tendency=tendency_type,
        tendency_text=_join(*tendency_parts),
        general_headline=general,
        provider_name=source.get("name"),
        provider_url=source.get("website"),
        unscheduled=bool(raw.get("unscheduled")),
    )


def _join(*parts: str | None) -> str | None:
    seen: list[str] = []
    for part in parts:
        if part and part not in seen:
            seen.append(part)
    return "\n\n".join(seen) or None


def select_current(
    bulletins: list[Bulletin], now: datetime, grace: timedelta
) -> tuple[Bulletin | None, bool]:
    """Den jetzt gültigen Bericht wählen: (Bericht, abgelaufen?).

    Ist gerade keiner gültig, wird der zuletzt abgelaufene noch `grace` lang gezeigt.
    """
    dated = [b for b in bulletins if b.valid_from and b.valid_until]
    current = [b for b in dated if b.is_valid(now)]
    if current:
        # Bei mehreren (z. B. außerplanmäßige Aktualisierung) gewinnt der neueste
        return max(current, key=lambda b: (b.published or b.valid_from, b.valid_from)), False
    past = [b for b in dated if b.valid_until <= now < b.valid_until + grace]
    if past:
        return max(past, key=lambda b: b.valid_until), True
    return None, False


# --- Texte ---------------------------------------------------------------


def format_bound(bound: int | str | None, lang: str) -> str | None:
    if bound is None:
        return None
    if isinstance(bound, int):
        return f"{bound} m"
    return LABELS[lang]["treeline"] if bound == "treeline" else str(bound)


def format_elevation(lower: int | str | None, upper: int | str | None, lang: str) -> str:
    """Höhenbereich als Text, z. B. "oberhalb 2200 m"."""
    labels = LABELS[lang]
    if lower is not None and upper is not None:
        return labels["between"].format(
            lower=format_bound(lower, lang), upper=format_bound(upper, lang)
        )
    if lower is not None:
        return labels["above"].format(bound=format_bound(lower, lang))
    if upper is not None:
        return labels["below"].format(bound=format_bound(upper, lang))
    return labels["all_elevations"]


def danger_text(level: int | None, lang: str) -> str | None:
    """Name einer Gefahrenstufe, z. B. 3 -> "erheblich"."""
    for name, value in DANGER_LEVELS.items():
        if value == level:
            return LABELS[lang]["danger"][name]
    return None


def describe_level(bulletin: Bulletin, lang: str) -> str:
    """Eine Zeile wie "3 – erheblich oberhalb 2200 m, 2 – mäßig darunter"."""
    labels = LABELS[lang]

    def one(level: int | None) -> str:
        if level is None:
            return labels["danger"]["no_rating"]
        return f"{level} – {danger_text(level, lang)}"

    def bands(period: str | None) -> str:
        above, below = bulletin.level("above", period), bulletin.level("below", period)
        bound = bulletin.elevation_bound
        if bound is None or above == below:
            return one(bulletin.level(period=period))
        return (
            f"{one(above)} {labels['above'].format(bound=format_bound(bound, lang))}, "
            f"{one(below)} {labels['below'].format(bound=format_bound(bound, lang))}"
        )

    if bulletin.has_daytime_change:
        return (
            f"{labels['period']['earlier']}: {bands('earlier')}; "
            f"{labels['period']['later']}: {bands('later')}"
        )
    return bands(None)


def describe_problem(problem: Problem, lang: str) -> dict[str, Any]:
    """Ein Lawinenproblem als Attribut-Dict mit lesbaren Texten."""
    labels = LABELS[lang]
    result: dict[str, Any] = {
        "type": problem.type,
        "name": labels["problem"].get(problem.type, problem.type),
        "aspects": [labels["aspect"].get(a, a) for a in problem.aspects],
        "elevation": format_elevation(problem.lower, problem.upper, lang),
    }
    if problem.frequency:
        result["frequency"] = labels["frequency"].get(problem.frequency, problem.frequency)
    if problem.size:
        result["avalanche_size"] = problem.size
        result["avalanche_size_text"] = labels["size"].get(problem.size)
    if problem.stability:
        result["snowpack_stability"] = labels["stability"].get(
            problem.stability, problem.stability
        )
    if problem.period != "all_day":
        result["period"] = labels["period"].get(problem.period, problem.period)
    if problem.comment:
        result["comment"] = problem.comment
    return result


def problem_parts(problem: Problem, lang: str) -> tuple[str, str]:
    """Ein Lawinenproblem als (Name, Einzelheiten in einer Zeile)."""
    labels = LABELS[lang]
    info = describe_problem(problem, lang)
    parts = [info["elevation"]]
    if info["aspects"]:
        parts.append(", ".join(info["aspects"]))
    if "frequency" in info:
        parts.append(info["frequency"])
    if "avalanche_size_text" in info:
        parts.append(f"{labels['size_title']}: {info['avalanche_size_text']}")
    if "period" in info:
        parts.append(info["period"])
    return info["name"], " · ".join(parts)


def problem_line(problem: Problem, lang: str) -> str:
    """Ein Lawinenproblem als eine Zeile für den formatierten Bericht."""
    name, detail = problem_parts(problem, lang)
    return f"**{name}** – {detail}"


def render_markdown(
    bulletin: Bulletin, lang: str, *, expired: bool = False, time_format=None
) -> str:
    """Der ganze Bericht als Markdown (für die Markdown-Karte)."""
    labels = LABELS[lang]
    fmt = time_format or (lambda moment: moment.strftime("%d.%m. %H:%M"))
    lines = [f"## {labels['report']} {bulletin.region_name or bulletin.region_id}", ""]
    lines.append(f"**{labels['level']}: {describe_level(bulletin, lang)}**")
    if bulletin.valid_from and bulletin.valid_until:
        lines.append(
            f"*{labels['valid']}: {fmt(bulletin.valid_from)} {labels['until']} "
            f"{fmt(bulletin.valid_until)}*"
        )
    if expired:
        lines += ["", f"⚠️ {labels['expired']}"]
    if bulletin.headline:
        lines += ["", f"### {bulletin.headline}"]
    if bulletin.assessment:
        lines += ["", bulletin.assessment]
    if bulletin.problems:
        lines += ["", f"### {labels['problems']}"]
        lines += [f"- {problem_line(problem, lang)}" for problem in bulletin.problems]
    for title, text in (
        (labels["snowpack"], bulletin.snowpack),
        (labels["weather"], bulletin.weather),
        (labels["travel_advisory"], bulletin.travel_advisory),
    ):
        if text:
            lines += ["", f"### {title}", "", text]
    if bulletin.tendency or bulletin.tendency_text:
        title = labels["tendency_title"]
        if bulletin.tendency:
            title += f": {labels['tendency'].get(bulletin.tendency, bulletin.tendency)}"
        lines += ["", f"### {title}"]
        if bulletin.tendency_text:
            lines += ["", bulletin.tendency_text]
    if bulletin.provider_name:
        source = bulletin.provider_name
        if bulletin.provider_url:
            source = f"[{source}]({bulletin.provider_url})"
        lines += ["", f"{labels['source']}: {source}"]
    return "\n".join(lines)
