"""Konstanten für die Integration Avalanche Warning (EAWS)."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "avalanche_warning"

CONF_REGION_ID = "region_id"
CONF_REGION_NAME = "region_name"
CONF_PROVIDER = "provider"
CONF_LANGUAGE = "language"
CONF_MAP_AREA = "map_area"
CONF_STATIONS = "stations"

LANGUAGES = ("de", "en")
DEFAULT_LANGUAGE = "de"

UPDATE_INTERVAL = timedelta(minutes=30)
# Ein abgelaufener Bericht wird noch so lange gezeigt, bis der neue da ist
EXPIRED_GRACE = timedelta(hours=24)
# Regionsgrenzen ändern sich höchstens einmal im Jahr
FEATURES_REFRESH = timedelta(hours=24)
# Lawinenereignisse: so lange gilt der zuletzt geladene Stand
INCIDENTS_REFRESH = timedelta(minutes=30)

# Europaweite Sammlung aller Lawinenberichte im Format CAAMLv6 (EAWS / pyAvaCore)
BULLETIN_URL = (
    "https://static.avalanche.report/eaws_bulletins/{date}/{date}-{provider}{suffix}.json"
)
REGION_GEOJSON_URL = (
    "https://regions.avalanches.org/micro-regions/{provider}_micro-regions.geojson.json"
)
REGION_NAMES_URL = "https://regions.avalanches.org/micro-regions_names/{lang}.json"
# Schneeprofile der Warndienste (dieselbe Quelle wie lawinen.report/profiles)
PROFILES_URL = (
    "https://avalanche.report/profiles-app/api/profiles/export"
    "?format=json&dateFrom={start}&dateTo={end}"
)
PROFILE_SVG_URL = (
    "https://avalanche.report/profiles-app/api/profiles/{id}/svg?lang={lang}&colorizeByGrain=true"
)
PROFILE_DAYS = 30
# Schneedeckenstabilität laut Test, von schlecht nach gut; Farben wie auf lawinen.report
STABILITIES: dict[str, str] = {
    "very-poor": "#a6611a",
    "poor": "#dfc27d",
    "fair": "#018571",
    "good": "#80cdc1",
    "no-test": "#f5f5f5",
}

ATTRIBUTION = "Daten: Lawinenwarndienste (EAWS), CC BY 4.0"

# Warndienste: Name (de, en), Bounding Box (lat_min, lon_min, lat_max, lon_max), Website
PROVIDERS: dict[str, dict] = {
    "AT-02": {"de": "Kärnten", "en": "Carinthia", "bbox": (46.36, 12.65, 47.14, 15.08), "url": "https://lawinenwarndienst.ktn.gv.at"},
    "AT-03": {"de": "Niederösterreich", "en": "Lower Austria", "bbox": (47.41, 14.46, 48.18, 16.38), "url": "https://www.lawinenwarndienst-niederoesterreich.at"},
    "AT-04": {"de": "Oberösterreich", "en": "Upper Austria", "bbox": (47.45, 13.43, 48.04, 14.78), "url": "https://www.land-oberoesterreich.gv.at/lawinenwarndienst.htm"},
    "AT-05": {"de": "Salzburg", "en": "Salzburg", "bbox": (46.93, 12.07, 47.84, 14.01), "url": "https://lawine.salzburg.at"},
    "AT-06": {"de": "Steiermark", "en": "Styria", "bbox": (46.63, 13.55, 47.84, 16.18), "url": "https://www.lawine-steiermark.at"},
    "AT-07": {"de": "Tirol", "en": "Tyrol", "bbox": (46.64, 10.09, 47.75, 12.97), "url": "https://lawinen.report"},
    "AT-08": {"de": "Vorarlberg", "en": "Vorarlberg", "bbox": (46.83, 9.52, 47.61, 10.25), "url": "https://www.vorarlberg.at/lawine"},
    "DE-BY": {"de": "Bayern", "en": "Bavaria", "bbox": (47.26, 9.96, 47.84, 13.11), "url": "https://www.lawinenwarndienst.bayern.de"},
    "IT-32-BZ": {"de": "Südtirol", "en": "South Tyrol", "bbox": (46.21, 10.37, 47.10, 12.49), "url": "https://lawinen.report"},
    "IT-32-TN": {"de": "Trentino", "en": "Trentino", "bbox": (45.66, 10.44, 46.54, 11.97), "url": "https://lawinen.report"},
    "CH": {"de": "Schweiz", "en": "Switzerland", "bbox": (45.82, 5.95, 47.81, 10.49), "url": "https://whiterisk.ch"},
    "FR": {"de": "Frankreich", "en": "France", "bbox": (41.70, -1.31, 46.40, 9.28), "url": "https://meteofrance.com/meteo-montagne"},
    "IT-21": {"de": "Piemont", "en": "Piedmont", "bbox": (44.06, 6.63, 46.46, 8.70), "url": "https://bollettini.aineva.it"},
    "IT-23": {"de": "Aostatal", "en": "Aosta Valley", "bbox": (45.47, 6.80, 45.99, 7.94), "url": "https://bollettini.aineva.it"},
    "IT-25": {"de": "Lombardei", "en": "Lombardy", "bbox": (44.68, 8.59, 46.63, 10.83), "url": "https://bollettini.aineva.it"},
    "IT-34": {"de": "Venetien", "en": "Veneto", "bbox": (45.53, 10.71, 46.68, 12.73), "url": "https://bollettini.aineva.it"},
    "IT-36": {"de": "Friaul-Julisch Venetien", "en": "Friuli Venezia Giulia", "bbox": (45.98, 12.32, 46.65, 13.72), "url": "https://bollettini.aineva.it"},
    "IT-57": {"de": "Marken", "en": "Marche", "bbox": (42.69, 12.19, 43.90, 13.74), "url": "https://bollettini.aineva.it"},
    "SI": {"de": "Slowenien", "en": "Slovenia", "bbox": (45.42, 13.38, 46.66, 16.08), "url": "https://meteo.arso.gov.si/met/en/weather/bulletin/mountain/avalanche/bulletin/"},
    "ES-CT": {"de": "Katalonien", "en": "Catalonia", "bbox": (42.12, 0.71, 42.79, 2.41), "url": "https://bpa.icgc.cat"},
    "ES-CT-L": {"de": "Val d'Aran", "en": "Val d'Aran", "bbox": (42.59, 0.64, 42.86, 1.04), "url": "https://lauegi.report"},
    "ES-AR": {"de": "Aragonien", "en": "Aragon", "bbox": (42.39, -0.86, 42.93, 0.77), "url": "https://aludes.aragon.es"},
    "AD": {"de": "Andorra", "en": "Andorra", "bbox": (42.44, 1.41, 42.66, 1.78), "url": "https://www.meteo.ad/en/snowstate"},
}

# Gebiet der Gefahrenkarte: nur der eigene Warndienst oder mehrere zusammen.
# Mit "bbox" (lat_min, lon_min, lat_max, lon_max) zeigt die Karte von den anderen
# Warndiensten nur Regionen, deren Mitte darin liegt (z. B. ohne Pyrenäen und Korsika).
MAP_AREA_PROVIDER = "provider"
_AUSTRIA = ("AT-02", "AT-03", "AT-04", "AT-05", "AT-06", "AT-07", "AT-08")
_ITALY = ("IT-21", "IT-23", "IT-25", "IT-32-BZ", "IT-32-TN", "IT-34", "IT-36", "IT-57")
MAP_AREAS: dict[str, dict] = {
    # Länder
    "austria": {"de": "Österreich", "en": "Austria", "providers": _AUSTRIA},
    "germany": {"de": "Deutschland", "en": "Germany", "providers": ("DE-BY",)},
    "switzerland": {"de": "Schweiz", "en": "Switzerland", "providers": ("CH",)},
    "france": {"de": "Frankreich", "en": "France", "providers": ("FR",)},
    "italy": {"de": "Italien", "en": "Italy", "providers": _ITALY},
    "slovenia": {"de": "Slowenien", "en": "Slovenia", "providers": ("SI",)},
    "spain": {"de": "Spanien", "en": "Spain", "providers": ("ES-CT", "ES-CT-L", "ES-AR")},
    "andorra": {"de": "Andorra", "en": "Andorra", "providers": ("AD",)},
    # Gebirge über Ländergrenzen
    "alps": {
        "de": "Alpen",
        "en": "Alps",
        "providers": (
            *_AUSTRIA, "DE-BY", "CH", "FR",
            *(p for p in _ITALY if p != "IT-57"), "SI",
        ),
        "bbox": (43.5, 4.5, 48.6, 17.5),
    },
    "pyrenees": {
        "de": "Pyrenäen",
        "en": "Pyrenees",
        "providers": ("FR", "ES-CT", "ES-CT-L", "ES-AR", "AD"),
        "bbox": (42.0, -2.5, 43.6, 3.5),
    },
    "all": {"de": "Alle Warndienste", "en": "All warning services", "providers": tuple(PROVIDERS)},
}
DEFAULT_MAP_AREA = MAP_AREA_PROVIDER

# CAAML-Gefahrenstufe -> Zahl (EAWS-Skala 1–5); "no_snow" = 0, "no_rating" = unbekannt
DANGER_LEVELS: dict[str, int] = {
    "no_snow": 0,
    "low": 1,
    "moderate": 2,
    "considerable": 3,
    "high": 4,
    "very_high": 5,
}
DANGER_RATINGS = [*DANGER_LEVELS, "no_rating"]

PROBLEM_TYPES = [
    "new_snow",
    "wind_slab",
    "persistent_weak_layers",
    "wet_snow",
    "gliding_snow",
    "cornices",
    "no_distinct_avalanche_problem",
    "favourable_situation",
]
TENDENCIES = ["decreasing", "steady", "increasing"]

ASPECT_ORDER = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]

# Texte für Attribute und den fertig formatierten Bericht (werden von HA nicht übersetzt)
LABELS: dict[str, dict] = {
    "de": {
        "danger": {
            "no_snow": "kein Schnee",
            "low": "gering",
            "moderate": "mäßig",
            "considerable": "erheblich",
            "high": "groß",
            "very_high": "sehr groß",
            "no_rating": "keine Bewertung",
        },
        "problem": {
            "new_snow": "Neuschnee",
            "wind_slab": "Triebschnee",
            "persistent_weak_layers": "Altschnee",
            "wet_snow": "Nassschnee",
            "gliding_snow": "Gleitschnee",
            "cornices": "Wechten",
            "no_distinct_avalanche_problem": "Kein ausgeprägtes Lawinenproblem",
            "favourable_situation": "Günstige Situation",
        },
        "tendency": {
            "decreasing": "abnehmend",
            "steady": "gleichbleibend",
            "increasing": "ansteigend",
        },
        "frequency": {
            "none": "kaum Gefahrenstellen",
            "few": "wenige Gefahrenstellen",
            "some": "einige Gefahrenstellen",
            "many": "viele Gefahrenstellen",
        },
        "stability": {
            "good": "gut",
            "fair": "mittel",
            "poor": "schwach",
            "very_poor": "sehr schwach",
        },
        "size": {1: "klein", 2: "mittel", 3: "groß", 4: "sehr groß", 5: "extrem groß"},
        "aspect": {"N": "N", "NE": "NO", "E": "O", "SE": "SO", "S": "S", "SW": "SW", "W": "W", "NW": "NW"},
        "period": {"all_day": "ganztags", "earlier": "vormittags", "later": "nachmittags"},
        "treeline": "Waldgrenze",
        "above": "oberhalb {bound}",
        "below": "unterhalb {bound}",
        "between": "{lower} bis {upper}",
        "all_elevations": "alle Höhenlagen",
        "level": "Gefahrenstufe",
        "report": "Lawinenbericht",
        "valid": "Gültig",
        "until": "bis",
        "problems": "Lawinenprobleme",
        "assessment": "Gefahrenbeurteilung",
        "snowpack": "Schneedecke",
        "weather": "Wetter",
        "travel_advisory": "Hinweise",
        "tendency_title": "Tendenz",
        "stability_title": "Schneedeckenstabilität",
        "size_title": "Lawinengröße",
        "source": "Quelle",
        "expired": "Dieser Bericht ist abgelaufen, ein neuer liegt noch nicht vor.",
        "map_title": "Lawinengefahr {area}",
        "map_valid": "Gültig bis {until}",
        "map_expired": "Abgelaufen seit {until}",
        "map_none": "Derzeit kein Lawinenbericht",
        "profile_stability": {
            "very-poor": "sehr schlecht",
            "poor": "schlecht",
            "fair": "mittel",
            "good": "gut",
            "no-test": "kein Test",
        },
    },
    "en": {
        "danger": {
            "no_snow": "no snow",
            "low": "low",
            "moderate": "moderate",
            "considerable": "considerable",
            "high": "high",
            "very_high": "very high",
            "no_rating": "no rating",
        },
        "problem": {
            "new_snow": "New snow",
            "wind_slab": "Wind slab",
            "persistent_weak_layers": "Persistent weak layers",
            "wet_snow": "Wet snow",
            "gliding_snow": "Gliding snow",
            "cornices": "Cornices",
            "no_distinct_avalanche_problem": "No distinct avalanche problem",
            "favourable_situation": "Favourable situation",
        },
        "tendency": {
            "decreasing": "decreasing",
            "steady": "steady",
            "increasing": "increasing",
        },
        "frequency": {
            "none": "hardly any danger spots",
            "few": "few danger spots",
            "some": "some danger spots",
            "many": "many danger spots",
        },
        "stability": {"good": "good", "fair": "fair", "poor": "poor", "very_poor": "very poor"},
        "size": {1: "small", 2: "medium", 3: "large", 4: "very large", 5: "extremely large"},
        "aspect": {a: a for a in ASPECT_ORDER},
        "period": {"all_day": "all day", "earlier": "morning", "later": "afternoon"},
        "treeline": "treeline",
        "above": "above {bound}",
        "below": "below {bound}",
        "between": "{lower} to {upper}",
        "all_elevations": "all elevations",
        "level": "Danger level",
        "report": "Avalanche bulletin",
        "valid": "Valid",
        "until": "until",
        "problems": "Avalanche problems",
        "assessment": "Danger assessment",
        "snowpack": "Snowpack",
        "weather": "Weather",
        "travel_advisory": "Travel advisory",
        "tendency_title": "Tendency",
        "stability_title": "Snowpack stability",
        "size_title": "Avalanche size",
        "source": "Source",
        "expired": "This bulletin has expired and no new one is available yet.",
        "map_title": "Avalanche danger {area}",
        "map_valid": "Valid until {until}",
        "map_expired": "Expired since {until}",
        "map_none": "No avalanche bulletin at the moment",
        "profile_stability": {
            "very-poor": "very poor",
            "poor": "poor",
            "fair": "fair",
            "good": "good",
            "no-test": "no test",
        },
    },
}
