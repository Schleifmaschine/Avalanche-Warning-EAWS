# Avalanche Warning (EAWS)

[![Validate](https://github.com/Schleifmaschine/Avalanche-Warning-EAWS/actions/workflows/validate.yml/badge.svg)](https://github.com/Schleifmaschine/Avalanche-Warning-EAWS/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Lawinenbericht und Gefahrenstufe der europäischen Lawinenwarndienste (EAWS) in Home Assistant – für jede Kleinregion in den Alpen, den Pyrenäen und im Apennin der Marken. Mit interaktiver Gefahrenkarte, Schneeprofilen, gemeldeten Lawinenabgängen und den Messstationen der Warndienste.

<img src="https://raw.githubusercontent.com/Schleifmaschine/Avalanche-Warning-EAWS/main/images/map-card.jpg" alt="Dashboard-Karte: Gefahrenkarte Tirol mit Schneeprofilen und Lawinenereignissen, darunter der Bericht der Region" width="600">

*English summary below.*

> **Inoffiziell.** Diese Integration steht in keiner Verbindung zur EAWS oder zu einem Lawinenwarndienst. Sie liest nur deren veröffentlichte, offene Daten.
>
> **Nur zur Information.** Sie ersetzt weder den offiziellen Lawinenbericht noch Ausbildung und Beurteilung im Gelände. Lies vor jeder Tour den Bericht beim Warndienst selbst.

## Funktionen

- **Gefahrenstufe deiner Kleinregion**, auch getrennt oberhalb und unterhalb der Höhengrenze, mit Tendenz und den Lawinenproblemen.
- **Der ganze Lawinenbericht** als formatierter Text (Markdown) für eine Markdown-Karte.
- **Interaktive Gefahrenkarte** als Dashboard-Karte: alle Kleinregionen in den Farben der europäischen Gefahrenskala, Höhengrenze geteilt dargestellt, Details per Tipp auf eine Region. Gebiet wählbar (Warndienst, Land, Alpen, Pyrenäen, alle).
- **Schneeprofile** der letzten 30 Tage auf der Karte und das neueste Profil deiner Region als Bild.
- **Lawinenereignisse** (gemeldete Abgänge mit Größe, Auslöser, beteiligten Personen und Fotos) der Warndienste in Österreich und Bayern, je Saison.
- **Messstationen** in Österreich, Bayern und Slowenien: Schneehöhe, Neuschnee bzw. Setzung, Temperatur und Wind als Sensoren, und auf Wunsch alle Stationen mit ihrer Schneehöhe auf der Karte.
- **Zweisprachig**: Bericht und Texte auf Deutsch oder Englisch.

## Installation

### Marketplace / HACS

1. **Einstellungen → Marketplace** (ältere Versionen: **HACS**) öffnen und nach **Avalanche Warning** suchen.
2. **Avalanche Warning (EAWS)** herunterladen und Home Assistant neu starten.

Oder direkt öffnen: [![Im Marketplace / HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Schleifmaschine&repository=Avalanche-Warning-EAWS&category=integration)

### Als benutzerdefiniertes Repository

Nur nötig, falls die Integration in der Suche nicht erscheint (z. B. bei einer älteren HACS-Version): **Marketplace / HACS** → ⋮ → **Benutzerdefinierte Repositories** → `https://github.com/Schleifmaschine/Avalanche-Warning-EAWS` mit der Kategorie **Integration** hinzufügen, dann wie oben herunterladen.

### Manuell

Den Ordner `custom_components/avalanche_warning` nach `config/custom_components/` kopieren und Home Assistant neu starten.

## Einrichtung

**Einstellungen → Geräte & Dienste → Integration hinzufügen → Avalanche Warning (EAWS)**

- **Standort auf der Karte wählen**: die Kleinregion wird zum Punkt gesucht, oder
- **Region aus der Liste wählen**: erst den Warndienst, dann die Kleinregion.
- **Sprache des Berichts**: Deutsch oder Englisch. Gibt ein Warndienst diese Sprache nicht heraus, kommt seine Standardfassung.

Für weitere Regionen die Integration erneut hinzufügen. Unter **Konfigurieren** lassen sich die Sprache, das Kartengebiet und die Messstationen ändern.

## Entities

Je Kleinregion ein Gerät mit:

| Entity | Inhalt |
|---|---|
| Gefahrenstufe | Höchste Stufe des Tages, 1–5 |
| Gefahrenstufe oben / unten | Stufe ober- und unterhalb der Höhengrenze |
| Gefahrenstufe Text | gering, mäßig, erheblich, groß, sehr groß |
| Höhengrenze | Grenze zwischen den beiden Stufen in m (Waldgrenze als Text im Attribut) |
| Lawinenproblem | Wichtigstes Problem; alle Probleme mit Exposition und Höhe als Attribute |
| Tendenz | abnehmend, gleichbleibend, ansteigend |
| Lawinenbericht | Bericht als Markdown im Attribut `markdown` |
| Veröffentlicht / Gültig bis | Zeitpunkte des Berichts |
| Schneeprofile | Anzahl der Profile der letzten 30 Tage in der Region |
| Gefahrenkarte (Bild) | Karte als SVG, für Benachrichtigungen und einfache Dashboards |
| Neuestes Schneeprofil (Bild) | Zeichnung des neuesten Profils der Region |

### Messstationen

Unter **Konfigurieren** wählst du beliebige Messstationen bis 40 km um deine Kleinregion (die nächsten zuerst, ❄ zeigt die aktuelle Schneehöhe). Jede wird ein eigenes Gerät „Messstation <Name>“ mit den Werten, die sie misst, alle 10 Minuten aktualisiert:

| Sensor | Einheit | Standard |
|---|---|---|
| Schneehöhe | cm | an |
| Schneehöhendifferenz 24 h (Neuschnee oder Setzung) | cm | an |
| Lufttemperatur | °C | an |
| Wind, Windspitze | km/h | an |
| Schneehöhendifferenz 48 h / 72 h, Schneeoberflächentemperatur, Luftfeuchte, Windrichtung, Niederschlag 24 h, Globalstrahlung | | aus (in den Entity-Einstellungen aktivierbar) |

Ist der letzte Messwert älter als 3 Stunden, zeigt der Sensor „unbekannt“. Die Attribute nennen Messzeit, Seehöhe und Kleinregion. Messstationen gibt es für Österreich, Bayern und Slowenien.

Beispiel für eine Markdown-Karte:

```yaml
type: markdown
content: "{{ state_attr('sensor.lawinenwarnung_<region>_lawinenbericht', 'markdown') }}"
```

## Dashboard-Karte

Die Integration liefert die Karte selbst aus und lädt sie in jedem Dashboard. Eine Ressource musst du nicht anlegen. Im Kartenauswahl-Dialog heißt sie **Avalanche Warning (EAWS) – Gefahrenkarte** und hat einen visuellen Editor.

<img src="https://raw.githubusercontent.com/Schleifmaschine/Avalanche-Warning-EAWS/main/images/legend-stations.jpg" alt="Aufgeklappte Legende: Schneeprofile und Lawinenereignisse ausgeblendet, Messstationen mit Schneehöhe eingeblendet" width="600">

*Aufgeklappte Legende: Schneeprofile und Lawinenereignisse sind per Häkchen ausgeblendet, die Messstationen zeigen ihre Schneehöhe.*

```yaml
type: custom:avalanche-warning-map-card
device: <Gerät der Region>
```

| Option | Standard | Bedeutung |
|---|---|---|
| `device` | – | Gerät einer eingerichteten Kleinregion (Pflicht) |
| `title` | – | Überschrift |
| `basemap` | `terrain` | Hintergrund: `terrain` (lawinen.report), `topo` (OpenTopoMap), `osm` (OpenStreetMap) oder `none` |
| `area` | Kartengebiet der Region | Gebiet beim Öffnen, z. B. `provider`, `austria`, `alps`, `france`, `andorra` |
| `show_area_select` | `true` | Auswahl des Gebiets auf der Karte |
| `show_profiles` | `true` | Schneeprofile auf der Karte |
| `show_incidents` | `true` | Lawinenereignisse (Österreich und Bayern) |
| `show_stations` | `false` | Messstationen mit aktueller Schneehöhe (Österreich, Bayern, Slowenien); Tipp auf eine Station zeigt alle Werte |
| `profiles_visible` | `true` | Schneeprofile beim Laden der Karte eingeblendet; mit `false` erst per Häkchen in der Legende |
| `incidents_visible` | `true` | Lawinenereignisse beim Laden eingeblendet |
| `stations_visible` | `true` | Messstationen beim Laden eingeblendet |
| `show_legend` | `true` | Legende unter der Karte; eingeklappt nur die Farben der Gefahrenstufen, ein Tipp klappt sie auf. Aufgeklappt lassen sich Schneeprofile, Lawinenereignisse und Messstationen per Häkchen auf der Karte aus- und einblenden, bis zum Neuladen |
| `show_details` | `true` | Details zur gewählten Region |

Nach einem Update einmal mit Strg+Umschalt+R neu laden, falls noch die alte Karte erscheint.

## Datenquellen

| Daten | Quelle | Lizenz |
|---|---|---|
| Lawinenberichte (CAAMLv6) | Sammlung der EAWS-Berichte auf `static.avalanche.report` | CC BY 4.0, die jeweiligen Warndienste |
| Regionsgrenzen und -namen | `regions.avalanches.org` (EAWS) | CC BY 4.0 |
| Schneeprofile | `avalanche.report/profiles-app` | CC BY 4.0, die jeweiligen Warndienste |
| Lawinenereignisse | Plattform ALBINA der Warndienste (z. B. `lawine.salzburg.at`) | die jeweiligen Warndienste |
| Messstationen | `lawinen.at/smet` und `static.avalanche.report/weather_stations` (wie die Wetterstationen auf lawinen.report) | die jeweiligen Betreiber, je Station angegeben (u. a. GeoSphere Austria, CC BY 4.0) |
| Hintergrundkarten | lawinen.report, OpenTopoMap, OpenStreetMap | siehe Angabe auf der Karte |

Die Quellenangabe steht an jeder Entity und auf der Karte. Die mitgelieferte Kartenbibliothek [Leaflet](https://leafletjs.com) steht unter der BSD-2-Clause-Lizenz (`frontend/leaflet/LICENSE`).

Berichte werden alle 30 Minuten abgefragt, Messstationen alle 10 Minuten, Regionsgrenzen einmal am Tag. Alle Regionen teilen sich die Downloads.

## Entfernen

1. **Einstellungen → Geräte & Dienste → Avalanche Warning (EAWS)**, je Eintrag ⋮ → **Löschen**.
2. Die Karten aus den Dashboards entfernen.
3. Die Integration im Marketplace/HACS entfernen (oder den Ordner `custom_components/avalanche_warning` löschen) und Home Assistant neu starten.

## Haftungsausschluss

Bereitgestellt wie besehen, ohne Gewähr. Die Daten stammen von Dritten und können fehlerhaft, verspätet oder unvollständig sein. Verlass dich bei Touren im freien Gelände nie allein auf diese Integration.

---

## English

Avalanche bulletin and danger level of the European avalanche warning services (EAWS) in Home Assistant, for any micro-region in the Alps, the Pyrenees and the Marche Apennines: danger level (also above and below the elevation boundary), tendency, avalanche problems, the full bulletin as Markdown, an interactive danger map card with snow profiles, reported avalanche incidents for Austria and Bavaria, and the automatic weather stations of the warning services (snow depth, snow change, temperature, wind) in Austria, Bavaria and Slovenia as sensors and on the map. Bulletins in German or English.

[![Open in the Marketplace / HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Schleifmaschine&repository=Avalanche-Warning-EAWS&category=integration)

**Install:** search for **Avalanche Warning** in the Marketplace/HACS (or use the button above), download, restart, then add **Avalanche Warning (EAWS)** under Settings → Devices & services. The map card (`custom:avalanche-warning-map-card`) is registered automatically. If it does not show up in the search, add `https://github.com/Schleifmaschine/Avalanche-Warning-EAWS` as a custom repository (category *Integration*).

**Unofficial and informational only.** Not affiliated with EAWS or any warning service. Never rely on it as your only source for backcountry decisions; always read the official bulletin. Data: the warning services (EAWS), CC BY 4.0. Code: MIT.
