/*
 * Avalanche Warning (EAWS) – interaktive Gefahrenkarte für das Home-Assistant-Dashboard.
 *
 * type: custom:avalanche-warning-map-card
 * device: <Gerät der Region>   (oder entity: image.<gerät>_gefahrenkarte)
 * basemap: terrain | topo | osm | none
 *
 * Regionsgrenzen, Berichte und Schneeprofile kommen über die WebSocket-Abfrage
 * "avalanche_warning/map" aus der Integration. Die Hintergrundkarte (Kacheln) und die
 * Profilzeichnungen lädt der Browser direkt vom jeweiligen Anbieter; mit
 * "basemap: none" zeichnet die Karte sich selbst und braucht keinen Kartendienst.
 */

const VERSION = "0.7.4";
const BASE = "/avalanche_warning/";
const SVG_NS = "http://www.w3.org/2000/svg";

const BASEMAPS = {
  terrain: {
    url: "https://static.avalanche.report/tms/{z}/{x}/{y}.webp",
    minZoom: 5,
    maxNativeZoom: 12,
    maxZoom: 13,
    attribution: 'Karte: <a href="https://lawinen.report" target="_blank" rel="noopener noreferrer">lawinen.report</a>',
    // Diese Kacheln brauchen keine Herkunftsangabe; OpenStreetMap und OpenTopoMap verlangen sie.
    referrerPolicy: "no-referrer",
  },
  topo: {
    url: "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png",
    minZoom: 5,
    maxNativeZoom: 17,
    maxZoom: 15,
    attribution: 'Kartendaten: © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a>-Mitwirkende, SRTM · Darstellung: © <a href="https://opentopomap.org" target="_blank" rel="noopener noreferrer">OpenTopoMap</a> (CC-BY-SA)',
    referrerPolicy: "strict-origin-when-cross-origin",
  },
  osm: {
    url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    minZoom: 5,
    maxNativeZoom: 19,
    maxZoom: 15,
    attribution: '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a>-Mitwirkende',
    // OpenStreetMap sperrt Kacheln ohne Herkunftsangabe; Home Assistant unterdrückt sie
    // seitenweit, also hier ausdrücklich die Adresse (nur Origin) mitschicken.
    referrerPolicy: "strict-origin-when-cross-origin",
  },
};
const DEFAULT_BASEMAP = "terrain";
// Lawinenereignisse: Farbe nach dem schwersten Personenschaden
const INVOLVEMENT_COLORS = { fatal: "#111111", injured: "#d32f2f", involved: "#f57c00", none: "#8a8a8a" };
// Ebenen, die sich in der Legende aus- und einschalten lassen; Startzustand je Karte
// über profiles_visible, incidents_visible und stations_visible
const TOGGLE_LAYERS = ["profiles", "incidents", "stations"];
const DANGER_LEVELS = { low: 1, moderate: 2, considerable: 3, high: 4, very_high: 5 };
const INCIDENT_PHOTO = /^https:\/\/[a-z0-9.-]+\/api\/incidents\/[A-Za-z0-9-]+\/attachment\/[A-Za-z0-9-]+$/;
const INCIDENT_PAGE = /^https:\/\/[a-z0-9.-]+\/incidents\?incident=[A-Za-z0-9-]+$/;
const PROFILE_IMAGE = /^https:\/\/avalanche\.report\/profiles-app\/api\/profiles\/[A-Za-z0-9_-]+\/svg\?/;

const TEXTS = {
  de: {
    loading: "Karte wird geladen …",
    unavailable: "Die Gefahrenkarte ist gerade nicht verfügbar.",
    render_failed: "Die Gefahrenkarte konnte nicht dargestellt werden.",
    missing: "Entität nicht gefunden",
    no_bulletin: "Für diese Region liegt derzeit kein Lawinenbericht vor.",
    no_rating: "kein Bericht",
    valid_until: "Gültig bis",
    expired: "Abgelaufen seit",
    tendency: "Tendenz",
    full_report: "Ganzer Bericht",
    assessment: "Gefahrenbeurteilung",
    snowpack: "Schneedecke",
    weather: "Wetter",
    source: "Quelle",
    home: "Meine Region",
    zoom_in: "Vergrößern",
    zoom_out: "Verkleinern",
    reset: "Ganze Karte",
    profiles: "Schneeprofile",
    profile: "Schneeprofil",
    stability: "Schneedeckenstabilität",
    elevation: "Seehöhe",
    aspect: "Exposition",
    slope: "Neigung",
    snow_height: "Schneehöhe",
    tests: "Tests",
    open_profile: "Profil in neuem Tab öffnen",
    profile_failed: "Die Profilzeichnung konnte nicht geladen werden.",
    back: "Bericht",
    label_entity: "Gefahrenkarte (Bild-Entität)",
    label_device: "Region",
    label_title: "Titel",
    label_basemap: "Hintergrundkarte",
    label_show_profiles: "Schneeprofile anzeigen",
    label_show_incidents: "Lawinenereignisse anzeigen",
    label_show_stations: "Messstationen anzeigen",
    label_visible_on_load: "Beim Laden eingeblendet",
    label_profiles_visible: "Schneeprofile eingeblendet",
    label_incidents_visible: "Lawinenereignisse eingeblendet",
    label_stations_visible: "Messstationen eingeblendet",
    stations: "Messstationen",
    station: "Messstation",
    stations_legend: "Schneehöhe in cm",
    st_snow_depth: "Schneehöhe",
    st_snow_change_24h: "24 h",
    st_snow_change_72h: "72 h",
    st_air_temperature: "Lufttemperatur",
    st_surface_temperature: "Schneeoberfläche",
    st_wind_speed: "Wind",
    st_wind_gust: "Böen",
    st_humidity: "Luftfeuchte",
    st_precipitation_24h: "Niederschlag 24 h",
    st_measured: "Gemessen",
    st_old: "älter als 3 Stunden",
    operator: "Betreiber",
    aspects: { NE: "NO", E: "O", SE: "SO" },
    incidents: "Lawinenereignisse",
    incident: "Lawinenereignis",
    incidents_none: "in dieser Saison keine gemeldet",
    inv_fatal: "tödlich",
    inv_injured: "Verletzte",
    inv_involved: "Personen erfasst",
    inv_none: "ohne Personen",
    size: "Größe",
    trigger: "Auslöser",
    danger: "Gefahrenstufe",
    persons: "Personen",
    involved: "erfasst",
    fully_buried: "ganz verschüttet",
    partly_buried: "teilverschüttet",
    injured: "verletzt",
    killed: "tot",
    photos: "Fotos",
    open_photo: "Foto groß anzeigen",
    close: "Schließen",
    previous_photo: "Vorheriges Foto",
    next_photo: "Nächstes Foto",
    sizes: { small: "klein", medium: "mittel", large: "groß", very_large: "sehr groß", extremely_large: "extrem groß" },
    triggers: { person: "Person", natural: "spontan", explosive: "Sprengung", snowmobile: "Fahrzeug", animal: "Tier",
                ice_fall: "Eisschlag", cornice_fall: "Wechtenbruch", rock_fall: "Steinschlag" },
    types: { slab: "Schneebrettlawine", loose: "Lockerschneelawine", glide: "Gleitschneelawine" },
    label_show_legend: "Legende anzeigen",
    legend: "Legende",
    label_show_details: "Bericht unter der Karte anzeigen",
    label_show_area_select: "Auswahl des Kartengebiets anzeigen",
    label_area: "Kartengebiet (Start)",
    area: "Kartengebiet",
    area_group_area: "Länder und Gebirge",
    area_group_service: "Bundesländer und Regionen",
    basemap_terrain: "Gelände (lawinen.report)",
    basemap_topo: "OpenTopoMap",
    basemap_osm: "OpenStreetMap",
    basemap_none: "Keine (ohne Kartendienst)",
  },
  en: {
    loading: "Loading map …",
    unavailable: "The danger map is not available right now.",
    render_failed: "The danger map could not be displayed.",
    missing: "Entity not found",
    no_bulletin: "There is currently no avalanche bulletin for this region.",
    no_rating: "no bulletin",
    valid_until: "Valid until",
    expired: "Expired since",
    tendency: "Tendency",
    full_report: "Full bulletin",
    assessment: "Danger assessment",
    snowpack: "Snowpack",
    weather: "Weather",
    source: "Source",
    home: "My region",
    zoom_in: "Zoom in",
    zoom_out: "Zoom out",
    reset: "Whole map",
    profiles: "Snow profiles",
    profile: "Snow profile",
    stability: "Snowpack stability",
    elevation: "Elevation",
    aspect: "Aspect",
    slope: "Slope",
    snow_height: "Snow depth",
    tests: "Tests",
    open_profile: "Open profile in a new tab",
    profile_failed: "The profile drawing could not be loaded.",
    back: "Bulletin",
    label_entity: "Danger map (image entity)",
    label_device: "Region",
    label_title: "Title",
    label_basemap: "Basemap",
    label_show_profiles: "Show snow profiles",
    label_show_incidents: "Show avalanche incidents",
    label_show_stations: "Show weather stations",
    label_visible_on_load: "Visible when loaded",
    label_profiles_visible: "Snow profiles visible",
    label_incidents_visible: "Avalanche incidents visible",
    label_stations_visible: "Weather stations visible",
    stations: "Weather stations",
    station: "Weather station",
    stations_legend: "snow depth in cm",
    st_snow_depth: "Snow depth",
    st_snow_change_24h: "24 h",
    st_snow_change_72h: "72 h",
    st_air_temperature: "Air temperature",
    st_surface_temperature: "Snow surface",
    st_wind_speed: "Wind",
    st_wind_gust: "gusts",
    st_humidity: "Humidity",
    st_precipitation_24h: "Precipitation 24 h",
    st_measured: "Measured",
    st_old: "older than 3 hours",
    operator: "Operator",
    incidents: "Avalanche incidents",
    incident: "Avalanche incident",
    incidents_none: "none reported this season",
    inv_fatal: "fatal",
    inv_injured: "injured",
    inv_involved: "persons caught",
    inv_none: "no persons",
    size: "Size",
    trigger: "Trigger",
    danger: "Danger level",
    persons: "Persons",
    involved: "caught",
    fully_buried: "fully buried",
    partly_buried: "partly buried",
    injured: "injured",
    killed: "killed",
    photos: "Photos",
    open_photo: "Show photo",
    close: "Close",
    previous_photo: "Previous photo",
    next_photo: "Next photo",
    sizes: { small: "small", medium: "medium", large: "large", very_large: "very large", extremely_large: "extremely large" },
    triggers: { person: "person", natural: "natural", explosive: "explosive", snowmobile: "vehicle", animal: "animal",
                ice_fall: "ice fall", cornice_fall: "cornice fall", rock_fall: "rock fall" },
    types: { slab: "slab avalanche", loose: "loose snow avalanche", glide: "glide avalanche" },
    label_show_legend: "Show legend",
    legend: "Legend",
    label_show_details: "Show bulletin below the map",
    label_show_area_select: "Show map area selector",
    label_area: "Map area (initial)",
    area: "Map area",
    area_group_area: "Countries and mountain ranges",
    area_group_service: "States and regions",
    basemap_terrain: "Terrain (avalanche.report)",
    basemap_topo: "OpenTopoMap",
    basemap_osm: "OpenStreetMap",
    basemap_none: "None (no map service)",
  },
};

// Kartengebiete für den Editor (wie in der Integration); nicht geladene fallen auf deren Gebiet zurück
const AREA_KEYS = ["provider", "austria", "germany", "switzerland", "france", "italy", "slovenia", "spain", "andorra", "alps", "pyrenees", "all", "AD", "IT-23", "ES-AR", "DE-BY", "FR", "IT-36", "ES-CT", "AT-02", "IT-25", "IT-57", "AT-03", "AT-04", "IT-21", "AT-05", "CH", "SI", "AT-06", "IT-32-BZ", "AT-07", "IT-32-TN", "ES-CT-L", "IT-34", "AT-08"];
const AREA_NAMES = {
  "de": {
    "provider": "Warndienst der Region",
    "austria": "Österreich",
    "germany": "Deutschland (Bayern)",
    "switzerland": "Schweiz",
    "france": "Frankreich (Alpen, Pyrenäen, Korsika)",
    "italy": "Italien",
    "slovenia": "Slowenien",
    "spain": "Spanien (Pyrenäen)",
    "andorra": "Andorra",
    "alps": "Alpen (alle Länder)",
    "pyrenees": "Pyrenäen (alle Länder)",
    "all": "Alle Warndienste",
    "AD": "Andorra",
    "IT-23": "Aostatal",
    "ES-AR": "Aragonien",
    "DE-BY": "Bayern",
    "FR": "Frankreich",
    "IT-36": "Friaul-Julisch Venetien",
    "ES-CT": "Katalonien",
    "AT-02": "Kärnten",
    "IT-25": "Lombardei",
    "IT-57": "Marken",
    "AT-03": "Niederösterreich",
    "AT-04": "Oberösterreich",
    "IT-21": "Piemont",
    "AT-05": "Salzburg",
    "CH": "Schweiz",
    "SI": "Slowenien",
    "AT-06": "Steiermark",
    "IT-32-BZ": "Südtirol",
    "AT-07": "Tirol",
    "IT-32-TN": "Trentino",
    "ES-CT-L": "Val d'Aran",
    "IT-34": "Venetien",
    "AT-08": "Vorarlberg"
  },
  "en": {
    "provider": "Warning service of the region",
    "austria": "Austria",
    "germany": "Germany (Bavaria)",
    "switzerland": "Switzerland",
    "france": "France (Alps, Pyrenees, Corsica)",
    "italy": "Italy",
    "slovenia": "Slovenia",
    "spain": "Spain (Pyrenees)",
    "andorra": "Andorra",
    "alps": "Alps (all countries)",
    "pyrenees": "Pyrenees (all countries)",
    "all": "All warning services",
    "AD": "Andorra",
    "IT-23": "Aosta Valley",
    "ES-AR": "Aragon",
    "DE-BY": "Bavaria",
    "FR": "France",
    "IT-36": "Friuli Venezia Giulia",
    "ES-CT": "Catalonia",
    "AT-02": "Carinthia",
    "IT-25": "Lombardy",
    "IT-57": "Marche",
    "AT-03": "Lower Austria",
    "AT-04": "Upper Austria",
    "IT-21": "Piedmont",
    "AT-05": "Salzburg",
    "CH": "Switzerland",
    "SI": "Slovenia",
    "AT-06": "Styria",
    "IT-32-BZ": "South Tyrol",
    "AT-07": "Tyrol",
    "IT-32-TN": "Trentino",
    "ES-CT-L": "Val d'Aran",
    "IT-34": "Veneto",
    "AT-08": "Vorarlberg"
  }
};

const MAX_ZOOM = 8; // nur für die selbst gezeichnete Karte
const CLICK_TOLERANCE = 6; // Pixel: darunter gilt eine Bewegung als Tippen

const STYLE = `
  :host { display: block; }
  ha-card { overflow: hidden; }
  /* Ohne Bericht darunter endet die Karte mit Legende oder Karte: dann unten Luft lassen */
  ha-card:has(> .detail[hidden]) { padding-bottom: 12px; }
  .header { padding: 16px 16px 4px; display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  /* Gebietsauswahl rechts neben dem Titel, auch am Handy; der Titel bricht notfalls um */
  select.area { flex: 0 1 auto; min-width: 0; max-width: 50%; margin-left: auto; text-overflow: ellipsis;
                font: inherit; font-size: .85rem; color: var(--primary-text-color);
                background: var(--card-background-color, transparent); padding: 5px 24px 5px 8px; border-radius: 8px;
                border: 1px solid var(--divider-color, rgba(127,127,127,.4)); cursor: pointer; }
  .title { flex: 1 1 auto; min-width: 0; overflow-wrap: anywhere;
           font-size: 1.25rem; font-weight: 500; line-height: 1.3; color: var(--primary-text-color); }
  .message { padding: 24px 16px; color: var(--secondary-text-color); }
  .message-detail { margin-top: 6px; font-size: .8rem; opacity: .8; word-break: break-word; }
  .map { position: relative; margin: 8px 8px 0; border-radius: 10px; overflow: hidden; isolation: isolate;
         background: var(--secondary-background-color, rgba(127,127,127,.12)); }
  .map svg.own { display: block; width: 100%; height: auto; user-select: none; -webkit-user-select: none;
                 touch-action: pan-y; cursor: grab; }
  .map svg.own.zoomed { touch-action: none; }
  .map svg.own.dragging { cursor: grabbing; }
  .map svg.own path[data-region] { cursor: pointer; transition: filter .12s; }
  .map svg.own path[data-region]:hover { filter: brightness(.9); }
  .map .home { fill: none; stroke: #111; stroke-width: 1.6; stroke-dasharray: 5 3; pointer-events: none;
               vector-effect: non-scaling-stroke; }
  .map .selected { fill: none; stroke: #111; stroke-width: 3.2; stroke-linejoin: round; pointer-events: none;
                   vector-effect: non-scaling-stroke; }
  .map .selected-halo { fill: none; stroke: #fff; stroke-width: 5.5; stroke-linejoin: round; pointer-events: none;
                        vector-effect: non-scaling-stroke; opacity: .85; }
  .lmap { position: relative; z-index: 0; width: 100%; min-height: 240px; background: #e9e9e6; font: inherit; }
  .lmap .leaflet-regions-pane { mix-blend-mode: multiply; }
  .lmap .leaflet-outline-pane, .lmap .leaflet-labels-pane { pointer-events: none; }
  .lmap .lvl { font-size: 13px; font-weight: 700; line-height: 20px; text-align: center; color: #111;
               text-shadow: 0 0 3px rgba(255,255,255,.9), 0 0 2px rgba(255,255,255,.9); }
  .lmap .lvl.dark { color: #fff; text-shadow: 0 0 3px rgba(0,0,0,.7); }
  .lmap .leaflet-interactive { cursor: pointer; }
  /* Chrome zeichnet sonst um die angeklickte Region einen rechteckigen Fokusrahmen */
  .lmap .leaflet-interactive:focus, .map svg.own path:focus { outline: none; }
  .lmap .leaflet-control-attribution { font-size: 10px; background: rgba(255,255,255,.75); color: #333; }
  .lmap .leaflet-control-attribution a { color: #1a5a8a; }
  .controls { position: absolute; top: 8px; right: 8px; z-index: 2; display: flex; flex-direction: column; gap: 4px; }
  .controls button { width: 32px; height: 32px; border-radius: 8px; border: 1px solid rgba(0,0,0,.25);
                     background: rgba(255,255,255,.92); color: #111; font-size: 18px; line-height: 1; cursor: pointer;
                     padding: 0; font-family: inherit; display: flex; align-items: center; justify-content: center; }
  .controls button svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 2.2;
                         stroke-linecap: round; stroke-linejoin: round; }
  .controls button:hover { background: #fff; }
  .controls button:disabled { opacity: .45; cursor: default; }
  .legend { display: flex; flex-wrap: wrap; gap: 6px 14px; padding: 10px 16px 0; font-size: .8rem;
            color: var(--secondary-text-color); }
  .legend + .legend { padding-top: 6px; }
  .legend span { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }
  .legend i { width: 14px; height: 14px; border-radius: 3px; border: 1px solid rgba(0,0,0,.35); display: inline-block; }
  .legend.round i { border-radius: 50%; border-color: #111; }
  .legend b { font-weight: 500; }
  .detail { padding: 12px 16px 16px; color: var(--primary-text-color); }
  .head { display: flex; align-items: center; gap: 12px; }
  .badge { flex: none; width: 44px; height: 44px; border-radius: 10px; display: flex; align-items: center;
           justify-content: center; font-size: 1.5rem; font-weight: 700; border: 1px solid rgba(0,0,0,.3); }
  .badge.round { border-radius: 50%; border: 2px solid #111; width: 30px; height: 30px; margin: 7px; }
  .peak { flex: none; display: flex; align-items: center; color: var(--primary-text-color); }
  .peak svg { display: block; width: 62px; height: 58px; overflow: visible; }
  .peak svg text { font: 700 14px/1 system-ui, sans-serif; text-anchor: middle; dominant-baseline: central; }
  .peak .bound { margin-left: 4px; font-size: .95rem; font-weight: 700; white-space: nowrap; }
  .name { font-size: 1.05rem; font-weight: 600; line-height: 1.25; }
  .name small { font-weight: 400; color: var(--secondary-text-color); margin-left: 6px; font-size: .78rem; }
  .desc { color: var(--secondary-text-color); font-size: .9rem; margin-top: 2px; }
  .headline { margin-top: 12px; font-weight: 500; }
  ul.problems { margin: 8px 0 0; padding-left: 20px; font-size: .92rem; }
  ul.problems li { margin: 2px 0; }
  .meta { margin-top: 10px; font-size: .82rem; color: var(--secondary-text-color); }
  .warn { color: var(--warning-color, #c77700); }
  details { margin-top: 10px; font-size: .92rem; }
  summary { cursor: pointer; color: var(--primary-color); font-weight: 500; }
  details h4 { margin: 12px 0 2px; font-size: .9rem; }
  details p { margin: 0; white-space: pre-line; line-height: 1.45; }
  a { color: var(--primary-color); }
  .plist { margin-top: 12px; }
  .plist h4 { margin: 0 0 6px; font-size: .9rem; font-weight: 500; }
  .plist div { display: flex; flex-wrap: wrap; gap: 6px; }
  button.chip { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px 4px 8px; border-radius: 14px;
                border: 1px solid var(--divider-color, rgba(127,127,127,.4)); background: transparent;
                color: var(--primary-text-color); font: inherit; font-size: .82rem; cursor: pointer; }
  button.chip:hover { background: var(--secondary-background-color, rgba(127,127,127,.15)); }
  button.chip i { width: 11px; height: 11px; border-radius: 50%; border: 1px solid #111; display: inline-block; }
  button.back { margin: 0 0 10px; padding: 0; border: 0; background: none; color: var(--primary-color);
                font: inherit; font-size: .88rem; cursor: pointer; }
  .facts { margin-top: 10px; font-size: .92rem; line-height: 1.5; }
  .profile-image { display: block; margin-top: 12px; background: #fff; border-radius: 8px; overflow: hidden;
                   border: 1px solid var(--divider-color, rgba(127,127,127,.3)); }
  .profile-image img { display: block; width: 100%; height: auto; }
  .legend i.tri { border: 0; border-radius: 0; clip-path: polygon(50% 0, 100% 100%, 0 100%); }
  .legend select.season { font: inherit; font-size: .8rem; padding: 1px 4px; border-radius: 6px;
                          border: 1px solid var(--divider-color, rgba(127,127,127,.4));
                          background: var(--card-background-color, transparent); color: inherit; }
  .legend .none { font-style: italic; }
  .legend .layer label { display: inline-flex; align-items: center; gap: 5px; cursor: pointer; }
  .legend .layer input { margin: 0; width: 15px; height: 15px; accent-color: var(--primary-color, #03a9f4); cursor: pointer; }
  .legend.off > span:not(.layer) { opacity: .4; }
  .legend-box { margin: 10px 16px 0; font-size: .8rem; }
  .legend-box > summary { display: flex; align-items: center; gap: 8px; list-style: none; width: fit-content;
                          color: var(--secondary-text-color); font-weight: 500; }
  .legend-box > summary::-webkit-details-marker { display: none; }
  .legend-box > summary::before { content: "▸"; transition: transform .15s; }
  .legend-box[open] > summary::before { transform: rotate(90deg); }
  .legend-box .chips { display: inline-flex; gap: 3px; }
  .legend-box .chips i { width: 18px; height: 16px; border-radius: 3px; border: 1px solid rgba(0,0,0,.35);
                         font: 700 10px/16px system-ui, sans-serif; text-align: center; color: #111; }
  .legend-box .chips i.light { color: #fff; }
  .legend-box .legend { padding-left: 0; padding-right: 0; }
  .legend-box[open] .chips { display: none; }
  button.chip i.tri { border: 0; border-radius: 0; clip-path: polygon(50% 0, 100% 100%, 0 100%); width: 12px; }
  .lmap .inc { background: none; border: 0; }
  .lmap .inc svg { display: block; width: 18px; height: 16px; overflow: visible; transition: transform .12s;
                   filter: drop-shadow(0 0 1px rgba(0,0,0,.55)); }
  .lmap .inc.active svg { transform: scale(1.5); }
  .tri-badge { flex: none; width: 44px; height: 40px; }
  .tri-badge svg { display: block; width: 100%; height: 100%; }
  .comment { margin-top: 10px; font-size: .92rem; line-height: 1.45; white-space: pre-line; }
  .photos { display: grid; grid-template-columns: repeat(auto-fill, minmax(110px, 1fr)); gap: 6px; margin-top: 12px; }
  .photos button { display: block; padding: 0; border: 0; border-radius: 6px; overflow: hidden; cursor: zoom-in;
                   background: rgba(127,127,127,.15); }
  dialog.photo-view { padding: 0; border: 0; background: transparent; max-width: 100vw; max-height: 100vh;
                      width: 100vw; height: 100vh; overflow: hidden; }
  dialog.photo-view::backdrop { background: rgba(0,0,0,.88); }
  .photo-view .frame { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; }
  .photo-view img { max-width: calc(100vw - 24px); max-height: calc(100vh - 72px); object-fit: contain;
                    border-radius: 4px; box-shadow: 0 4px 24px rgba(0,0,0,.5); }
  .photo-view button { position: absolute; border: 0; border-radius: 50%; width: 44px; height: 44px; cursor: pointer;
                       background: rgba(0,0,0,.55); color: #fff; font: 400 28px/44px system-ui, sans-serif; padding: 0; }
  .photo-view button:hover { background: rgba(0,0,0,.8); }
  .photo-view .close { top: 12px; right: 12px; }
  .photo-view .prev { left: 12px; top: 50%; transform: translateY(-50%); }
  .photo-view .next { right: 12px; top: 50%; transform: translateY(-50%); }
  .photo-view .count { position: absolute; bottom: 14px; left: 0; right: 0; text-align: center; color: #fff;
                       font-size: .85rem; text-shadow: 0 1px 3px #000; }
  .photos img { display: block; width: 100%; height: 90px; object-fit: cover; }
  .lmap .stn { background: none; border: 0; display: flex; align-items: center; justify-content: center; }
  .lmap .stn span { min-width: 16px; padding: 0 4px; border-radius: 8px; background: #5e35b1; color: #fff;
                    border: 1.5px solid #fff; font: 700 10px/13px system-ui, sans-serif; text-align: center;
                    box-shadow: 0 0 2px rgba(0,0,0,.6); transition: transform .12s; }
  .lmap .stn span::before { content: "❄"; margin-right: 1px; font-weight: 400; }
  .lmap .stn.active span { transform: scale(1.35); background: #311b92; }
  .lmap.compact .stn span { min-width: 0; width: 7px; height: 7px; padding: 0; border-radius: 50%;
                            font-size: 0; line-height: 0; border-width: 1px; }
  .lmap.compact .stn span::before { content: none; }
  .lmap.compact .stn.active span { width: 11px; height: 11px; }
  .legend i.stn-key { border-color: #fff; border-radius: 6px; background: #5e35b1; width: 16px; }
  .stn-badge { flex: none; display: flex; align-items: center; justify-content: center; min-width: 44px; height: 40px;
               padding: 0 6px; box-sizing: border-box; border-radius: 20px; border: 0; background: #5e35b1;
               color: #fff; font-weight: 700; font-size: 1.05rem; }
  .stale { opacity: .7; font-style: italic; }
`;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

/** Dreieck eines Lawinenereignisses (nur feste Werte, kein Text aus den Daten). */
function triangleSvg(color) {
  return `<svg viewBox="0 0 20 18" aria-hidden="true"><path d="M10 1.2 L19 16.8 H1 Z" fill="${color}" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
}

/** Wie schwer Personen betroffen waren: fatal, injured, involved oder none. */
function involvement(incident) {
  if (incident.fatalities) return "fatal";
  if (incident.injured) return "injured";
  if (incident.involved || incident.person_involvement === "Yes") return "involved";
  return "none";
}

/** Gewählte Werte einer Messstation mit Einheit; null, wenn sie fehlen. */
function stationValue(station, key, digits = 0) {
  const value = station.values && station.values[key];
  return value === null || value === undefined ? null : Number(value).toFixed(digits);
}

const STATION_LINK = /^https:\/\/[^\s"'<>]+$/;

let leafletPromise;
/** Die mitgelieferte Kartenbibliothek Leaflet laden (einmal für alle Karten). */
function loadLeaflet() {
  if (!leafletPromise) {
    leafletPromise = Promise.all([
      import(`${BASE}leaflet/leaflet-src.esm.js?v=${VERSION}`),
      fetch(`${BASE}leaflet/leaflet.css?v=${VERSION}`).then((response) => {
        if (!response.ok) throw new Error(`leaflet.css: ${response.status}`);
        return response.text();
      }),
    ]).then(([L, css]) => ({ L, css })).catch((err) => {
      leafletPromise = undefined;
      throw err;
    });
  }
  return leafletPromise;
}

class AvalancheWarningMapCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = null;
    this._hass = null;
    this._data = null;
    this._revision = undefined;
    this._selected = null; // gewählte Region
    this._profile = null; // gewähltes Schneeprofil
    this._incident = null; // gewähltes Lawinenereignis
    this._incidentData = null; // Antwort von avalanche_warning/incidents
    this._season = null; // gewählte Saison; null = laufende
    this._incidentRequest = 0;
    this._station = null; // gewählte Messstation
    this._stationData = null; // Antwort von avalanche_warning/stations
    this._stationRequest = 0;
    this._request = 0;
    this._renderToken = 0;
    this._els = null;
    // selbst gezeichnete Karte
    this._base = null;
    this._view = null;
    this._pointers = new Map();
    this._gesture = null;
    // Karte mit Hintergrund
    this._map = null;
    this._mapMode = null;
    this._layers = null;
  }

  // --- Lovelace -----------------------------------------------------------

  static getStubConfig(hass) {
    const defaults = {
      show_profiles: true, show_incidents: true, show_legend: true, show_details: true, show_area_select: true,
    };
    const entity = Object.keys(hass.states).find(
      (id) => id.startsWith("image.") && hass.states[id].attributes.revision !== undefined
        && hass.states[id].attributes.levels !== undefined
    );
    const device = entity && hass.entities && hass.entities[entity] && hass.entities[entity].device_id;
    return device ? { device, ...defaults } : { entity: entity || "", ...defaults };
  }

  static getConfigForm() {
    const texts = (hass) => TEXTS[(hass && hass.language || "de").split("-")[0]] || TEXTS.en;
    return {
      schema: [
        // Die Region (Gerät) statt einer Entität: die Karte sucht sich ihre Gefahrenkarte selbst
        { name: "device", required: true, selector: { device: { integration: "avalanche_warning" } } },
        { name: "title", selector: { text: {} } },
        {
          name: "basemap",
          selector: {
            select: {
              mode: "dropdown",
              options: ["terrain", "topo", "osm", "none"].map((value) => ({
                value,
                label: TEXTS.de[`basemap_${value}`],
              })),
            },
          },
        },
        { name: "show_profiles", selector: { boolean: {} } },
        { name: "show_incidents", selector: { boolean: {} } },
        { name: "show_stations", selector: { boolean: {} } },
        {
          // Ob die Punkte beim Laden eingeblendet sind; in der Legende lassen sie sich umschalten
          name: "visible_on_load",
          type: "expandable",
          flatten: true,
          schema: [
            { name: "profiles_visible", default: true, selector: { boolean: {} } },
            { name: "incidents_visible", default: true, selector: { boolean: {} } },
            { name: "stations_visible", default: true, selector: { boolean: {} } },
          ],
        },
        { name: "show_legend", selector: { boolean: {} } },
        { name: "show_details", selector: { boolean: {} } },
        { name: "show_area_select", selector: { boolean: {} } },
        {
          name: "area",
          selector: {
            select: {
              mode: "dropdown",
              options: AREA_KEYS.map((value) => ({ value, label: AREA_NAMES.de[value] })),
            },
          },
        },
      ],
      computeLabel: (schema, hass) => texts(hass)[`label_${schema.name}`] || schema.name,
    };
  }

  setConfig(config) {
    if (!config || !(config.device || config.entity)) {
      throw new Error("device fehlt (die Region der Lawinenwarnung)");
    }
    if (config.basemap !== undefined && config.basemap !== "none" && !BASEMAPS[config.basemap]) {
      throw new Error(`basemap: ${Object.keys(BASEMAPS).join(", ")} oder none`);
    }
    this._config = {
      basemap: DEFAULT_BASEMAP, show_profiles: true, show_incidents: true, show_legend: true, show_details: true,
      show_area_select: true, ...config,
    };
    this._hidden = null;
    this._incidentData = null;
    this._incident = null;
    this._stationData = null;
    this._station = null;
    this._area = undefined;
    this._revision = undefined;
    this._data = null;
    this._view = null;
    this._teardown();
    if (this._hass) this.hass = this._hass;
  }

  getCardSize() {
    return this._config && this._config.show_details ? 9 : 6;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  /**
   * Die Bild-Entität „Gefahrenkarte“. Ist eine andere Entität derselben Region gewählt
   * (z. B. „Neuestes Schneeprofil“), wird die Gefahrenkarte desselben Geräts verwendet.
   */
  _mapEntity(hass) {
    const id = this._config.entity;
    const isMap = (entityId) => {
      const state = hass.states[entityId];
      return Boolean(state && state.attributes.levels !== undefined);
    };
    const entities = hass.entities || {};
    // Gewählte Region hat Vorrang vor einer (älteren) Entitätsangabe
    const device = this._config.device || (!isMap(id) && entities[id] && entities[id].device_id);
    if (!device) return id;
    return Object.keys(entities).find(
      (other) => other.startsWith("image.") && entities[other].device_id === device && isMap(other)
    ) || id || this._config.device;
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._config) return;
    this._entity = this._mapEntity(hass);
    const state = hass.states[this._entity];
    const revision = state ? `${this._entity}|${state.state}|${state.attributes.revision}` : "missing";
    if (revision === this._revision) return;
    this._revision = revision;
    if (!state) {
      this._showMessage(`${this._t("missing")}: ${this._entity}`);
    } else if (state.state === "unavailable") {
      this._showMessage(this._t("unavailable"));
    } else {
      this._load();
    }
  }

  connectedCallback() {
    if (this._data && !this._els) this._renderSafely();
  }

  disconnectedCallback() {
    // Die Karte hängt an Bildschirmgrößen und Ereignissen: beim Entfernen sauber abbauen
    this._teardown();
  }

  // --- Daten --------------------------------------------------------------

  _t(key) {
    const lang = (this._data && this._data.language)
      || (this._hass && this._hass.language || "de").split("-")[0];
    return (TEXTS[lang] || TEXTS.en)[key];
  }

  async _load() {
    const request = ++this._request;
    if (!this._data) this._showMessage(this._t("loading"));
    try {
      if (this._area === undefined) {
        // Eine im Dashboard gemerkte Wahl gilt nur, wenn die Auswahl sichtbar ist; in der
        // Vorschau des Editors immer das eingestellte Startgebiet
        const stored = this.preview || this._config.show_area_select === false ? null : this._storedArea();
        this._area = stored || this._config.area || null;
      }
      const message = { type: "avalanche_warning/map", entity_id: this._entity };
      if (this._area) message.area = this._area;
      const data = await this._hass.callWS(message);
      if (request !== this._request) return;
      this._data = data;
      if (!this._selected || !data.regions[this._selected]) this._selected = data.selected;
      if (this._profile && !this._profiles().some((profile) => profile.id === this._profile)) this._profile = null;
      if (this._incidentData && this._incidentData.area !== data.area) {
        this._incidentData = null;
        this._incident = null;
      }
      if (this._stationData && this._stationData.area !== data.area) {
        this._stationData = null;
        this._station = null;
      }
    } catch (err) {
      if (request !== this._request) return;
      console.error("avalanche-warning-map-card: Kartendaten konnten nicht geladen werden", err);
      this._data = null;
      this._showMessage(this._t("unavailable"), this._errorText(err));
      return;
    }
    await this._renderSafely();
    this._loadIncidents();
    this._loadStations();
  }

  /** Messstationen im Gebiet nachladen (Österreich, Bayern, Slowenien). */
  async _loadStations() {
    const request = ++this._stationRequest;
    if (!this._config.show_stations || !this._data) {
      this._stationData = null;
      return;
    }
    let result = null;
    try {
      result = await this._hass.callWS({ type: "avalanche_warning/stations", entity_id: this._entity, area: this._data.area });
    } catch (err) {
      console.warn("avalanche-warning-map-card: Messstationen konnten nicht geladen werden", err);
    }
    if (request !== this._stationRequest) return;
    this._stationData = result && result.supported ? result : null;
    if (this._station && !this._stations().some((item) => item.key === this._station)) this._station = null;
    if (!this._els) return;
    if (this._config.show_legend) this._els.legend.replaceChildren(...this._legend());
    if (this._map && this._layers) this._drawStations();
    this._applySelection(false);
  }

  /** Stationen mit aktueller Schneehöhe; nur sie stehen auf der Karte. */
  _stations() {
    if (!this._config.show_stations || !this._stationData) return [];
    return this._stationData.stations.filter((station) => station.current && stationValue(station, "snow_depth") !== null);
  }

  /** Lawinenereignisse im Gebiet nachladen (nur Warndienste mit Ereignis-Datenbank). */
  async _loadIncidents() {
    const request = ++this._incidentRequest;
    if (!this._config.show_incidents || !this._data) {
      this._incidentData = null;
      return;
    }
    const message = { type: "avalanche_warning/incidents", entity_id: this._entity, area: this._data.area };
    if (this._season) message.season = this._season;
    let result = null;
    try {
      result = await this._hass.callWS(message);
    } catch (err) {
      console.warn("avalanche-warning-map-card: Lawinenereignisse konnten nicht geladen werden", err);
    }
    if (request !== this._incidentRequest) return;
    this._incidentData = result && result.supported ? result : null;
    if (this._incident && !this._incidents().some((item) => item.id === this._incident)) this._incident = null;
    if (!this._els) return;
    if (this._config.show_legend) this._els.legend.replaceChildren(...this._legend());
    if (this._map && this._layers) this._drawIncidents();
    this._applySelection(false);
  }

  _incidents() {
    return this._config.show_incidents && this._incidentData && this._incidentData.incidents || [];
  }

  _regionIncidents(regionId) {
    return this._incidents().filter(
      (incident) => incident.region === regionId || (incident.region || "").startsWith(`${regionId}-`)
    );
  }

  _chooseSeason(season) {
    this._season = season;
    this._incident = null;
    this._loadIncidents();
  }

  /** Im Dashboard gewähltes Kartengebiet: je Browser und Entität gemerkt. */
  _storedArea() {
    try {
      return window.localStorage.getItem(this._areaKey());
    } catch (err) {
      return null;
    }
  }

  _areaKey() {
    return `avalanche-warning-area:${this._entity}:${this._config.area || ""}`;
  }

  _chooseArea(area) {
    if (area === this._area) return;
    this._area = area;
    this._view = null;
    this._incidentData = null;
    this._incident = null;
    this._stationData = null;
    this._station = null;
    try {
      window.localStorage.setItem(this._areaKey(), area);
    } catch (err) {
      // ohne Speicher gilt die Wahl nur bis zum Neuladen
    }
    this._load();
  }

  _areaSelect() {
    const data = this._data;
    if (!this._config.show_area_select || !data || !data.areas || data.areas.length < 2) return null;
    const select = el("select", "area");
    select.setAttribute("aria-label", this._t("area"));
    const groups = {};
    for (const area of data.areas) {
      const option = el("option", null, area.name);
      option.value = area.id;
      option.selected = area.id === data.area;
      const key = area.group || "area";
      if (!groups[key]) {
        groups[key] = el("optgroup");
        groups[key].label = this._t(`area_group_${key}`) || key;
        select.append(groups[key]);
      }
      groups[key].append(option);
    }
    select.addEventListener("change", () => this._chooseArea(select.value));
    return select;
  }

  _errorText(err) {
    if (!err) return "";
    return [err.code, err.message || (typeof err === "string" ? err : "")].filter(Boolean).join(": ");
  }

  /** Zeichnen; ein Fehler dabei darf die Karte nicht leer zurücklassen. */
  async _renderSafely() {
    try {
      await this._render();
    } catch (err) {
      console.error("avalanche-warning-map-card: Die Karte konnte nicht gezeichnet werden", err);
      this._showMessage(this._t("render_failed"), this._errorText(err));
    }
  }

  /**
   * Ausgeblendete Ebenen. Beim Laden gilt die Einstellung der Karte (z. B.
   * stations_visible: false); ein Häkchen in der Legende gilt bis zum Neuladen.
   */
  _hiddenLayers() {
    if (!this._hidden) {
      this._hidden = new Set(TOGGLE_LAYERS.filter((name) => this._config && this._config[`${name}_visible`] === false));
    }
    return this._hidden;
  }

  _toggleLayer(name, visible) {
    const hidden = this._hiddenLayers();
    if (visible) hidden.delete(name);
    else hidden.add(name);
    this._applyLayerVisibility();
  }

  /** Ausgeschaltete Ebenen auf der Karte verbergen; die Punkte bleiben gezeichnet. */
  _applyLayerVisibility() {
    if (!this._map) return;
    const hidden = this._hiddenLayers();
    for (const name of TOGGLE_LAYERS) {
      const pane = this._map.getPane(name);
      if (pane) pane.style.display = hidden.has(name) ? "none" : "";
    }
  }

  _profiles() {
    return this._config.show_profiles && this._data && this._data.profiles || [];
  }

  _regionProfiles(regionId) {
    return this._profiles().filter(
      (profile) => profile.region === regionId || (profile.region || "").startsWith(`${regionId}-`)
    );
  }

  // --- Aufbau -------------------------------------------------------------

  _teardown() {
    this._renderToken += 1;
    if (this._observer) this._observer.disconnect();
    this._observer = null;
    if (this._map) this._map.remove();
    this._map = null;
    this._mapMode = null;
    this._layers = null;
    this._els = null;
    this._svg = null;
  }

  /** Ein Foto bildschirmfüllend über allem zeigen; mit Pfeilen zu den anderen. */
  _showPhoto(urls, start, alt) {
    if (this._photoView) this._photoView.close();
    const dialog = el("dialog", "photo-view");
    dialog.setAttribute("aria-label", alt);
    const frame = el("div", "frame");
    const image = el("img");
    image.alt = alt;
    image.referrerPolicy = "no-referrer";
    const count = el("div", "count");
    const button = (className, text, label, action) => {
      const node = el("button", className, text);
      node.type = "button";
      node.title = label;
      node.setAttribute("aria-label", label);
      node.addEventListener("click", (event) => { event.stopPropagation(); action(); });
      return node;
    };
    let index = start;
    const show = (next) => {
      index = (next + urls.length) % urls.length;
      image.src = urls[index];
      count.textContent = urls.length > 1 ? `${index + 1} / ${urls.length}` : "";
    };
    frame.append(image);
    dialog.append(frame, count, button("close", "×", this._t("close"), () => dialog.close()));
    if (urls.length > 1) {
      dialog.append(
        button("prev", "‹", this._t("previous_photo"), () => show(index - 1)),
        button("next", "›", this._t("next_photo"), () => show(index + 1)),
      );
    }
    // Tipp neben das Foto schließt; Pfeiltasten blättern
    frame.addEventListener("click", (event) => { if (event.target === frame) dialog.close(); });
    dialog.addEventListener("keydown", (event) => {
      if (urls.length > 1 && event.key === "ArrowLeft") show(index - 1);
      if (urls.length > 1 && event.key === "ArrowRight") show(index + 1);
    });
    let startX = null;
    dialog.addEventListener("pointerdown", (event) => { startX = event.clientX; });
    dialog.addEventListener("pointerup", (event) => {
      if (startX === null || urls.length < 2) return;
      const dx = event.clientX - startX;
      startX = null;
      if (Math.abs(dx) > 50) show(index + (dx < 0 ? 1 : -1));
    });
    dialog.addEventListener("close", () => {
      dialog.remove();
      if (this._photoView === dialog) this._photoView = null;
    });
    show(start);
    this.shadowRoot.append(dialog);
    this._photoView = dialog;
    dialog.showModal();
  }

  _title() {
    return this._config.title !== undefined ? this._config.title : this._data && this._data.title;
  }

  _showMessage(text, detail) {
    this._teardown();
    const card = el("ha-card");
    const title = this._title();
    if (title) {
      const header = el("div", "header");
      header.append(el("div", "title", title));
      card.append(header);
    }
    const message = el("div", "message", text);
    if (detail) message.append(el("div", "message-detail", detail));
    card.append(message);
    this.shadowRoot.replaceChildren(el("style", null, STYLE), card);
  }

  /** Das Gerüst der Karte einmal anlegen; danach werden nur die Inhalte erneuert. */
  _skeleton() {
    if (this._els) return this._els;
    const els = {
      style: el("style", null, STYLE),
      leafletStyle: el("style"),
      card: el("ha-card"),
      header: el("div", "header"),
      map: el("div", "map"),
      legend: el("div"),
      detail: el("div", "detail"),
    };
    els.card.append(els.header, els.map, els.legend, els.detail);
    this.shadowRoot.replaceChildren(els.style, els.leafletStyle, els.card);
    this._els = els;
    return els;
  }

  async _render() {
    const token = ++this._renderToken;
    const data = this._data;
    let mode = this._config.basemap;
    let leaflet = null;
    if (mode !== "none" && data.shapes && Object.keys(data.shapes).length) {
      try {
        leaflet = await loadLeaflet();
      } catch (err) {
        console.warn("avalanche-warning-map-card: Leaflet konnte nicht geladen werden", err);
      }
      // Inzwischen neu gezeichnet oder abgebaut?
      if (token !== this._renderToken || data !== this._data) return;
    }
    if (!leaflet) mode = "none";

    const els = this._skeleton();
    const title = this._title();
    const areaSelect = this._areaSelect();
    els.header.replaceChildren(...[title ? el("div", "title", title) : null, areaSelect].filter(Boolean));
    els.header.hidden = !title && !areaSelect;
    els.detail.hidden = !this._config.show_details;

    if (mode !== "none") {
      try {
        this._renderLeaflet(leaflet, mode);
      } catch (err) {
        console.error("avalanche-warning-map-card: Hintergrundkarte fehlgeschlagen, zeichne ohne", err);
        mode = "none";
      }
    }
    if (mode === "none") this._renderOwnMap();
    // Nach der Karte: die Schalter der Legende gibt es nur mit Hintergrundkarte
    els.legend.replaceChildren(...(this._config.show_legend ? this._legend() : []));
    this._applySelection(false);
  }

  _controls(actions) {
    const controls = el("div", "controls");
    this._buttons = {};
    // Eigene Symbole statt Schriftzeichen: die sehen je nach Gerät und Schrift sehr verschieden aus
    for (const [key, icon, action] of [
      ["in", "M12 5v14M5 12h14", actions.zoomIn],
      ["out", "M5 12h14", actions.zoomOut],
      ["reset", "M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5", actions.reset],
    ]) {
      const button = el("button");
      const svg = document.createElementNS(SVG_NS, "svg");
      svg.setAttribute("viewBox", "0 0 24 24");
      svg.setAttribute("aria-hidden", "true");
      const path = document.createElementNS(SVG_NS, "path");
      path.setAttribute("d", icon);
      svg.append(path);
      button.append(svg);
      button.type = "button";
      button.title = this._t(key === "in" ? "zoom_in" : key === "out" ? "zoom_out" : "reset");
      button.setAttribute("aria-label", button.title);
      button.addEventListener("click", action);
      this._buttons[key] = button;
      controls.append(button);
    }
    return controls;
  }

  _legend() {
    const data = this._data;
    const legend = el("div", "legend");
    const entry = (color, text) => {
      const item = el("span");
      const swatch = el("i");
      swatch.style.background = color;
      item.append(swatch, document.createTextNode(text));
      return item;
    };
    for (const level of ["1", "2", "3", "4", "5"]) {
      legend.append(entry(data.colors[level], `${level} ${data.danger_names[level]}`));
    }
    legend.append(entry(data.no_rating_color, this._t("no_rating")));
    const rows = [legend];
    const hidden = this._hiddenLayers();
    // Überschrift einer Ebene mit Schalter; nur mit Hintergrundkarte stehen die Punkte darauf
    const toggle = (name, row, text) => {
      const heading = el("span", "layer");
      if (!this._map) {
        heading.append(el("b", null, `${text}:`));
        return heading;
      }
      const label = el("label");
      const box = el("input");
      box.type = "checkbox";
      box.checked = !hidden.has(name);
      row.classList.toggle("off", !box.checked);
      box.addEventListener("change", () => {
        row.classList.toggle("off", !box.checked);
        this._toggleLayer(name, box.checked);
      });
      label.append(box, el("b", null, `${text}:`));
      heading.append(label);
      return heading;
    };
    if (this._profiles().length && data.stability_colors) {
      const stability = el("div", "legend round");
      stability.append(toggle("profiles", stability, this._t("profiles")));
      for (const [key, color] of Object.entries(data.stability_colors)) {
        stability.append(entry(color, data.stability_names[key] || key));
      }
      rows.push(stability);
    }
    const incidents = this._incidentData;
    if (this._config.show_incidents && incidents) {
      const row = el("div", "legend");
      const heading = toggle("incidents", row, this._t("incidents"));
      if (incidents.seasons.length > 1) {
        const select = el("select", "season");
        select.setAttribute("aria-label", this._t("incidents"));
        for (const season of incidents.seasons) {
          const option = el("option", null, `${season}/${String(season + 1).slice(2)}`);
          option.value = String(season);
          option.selected = season === incidents.season;
          select.append(option);
        }
        select.addEventListener("change", () => this._chooseSeason(Number(select.value)));
        heading.append(select);
      }
      row.append(heading);
      if (incidents.incidents.length) {
        for (const key of ["fatal", "injured", "involved", "none"]) {
          const item = entry(INVOLVEMENT_COLORS[key], this._t(`inv_${key}`));
          item.querySelector("i").classList.add("tri");
          row.append(item);
        }
      } else {
        row.append(el("span", "none", this._t("incidents_none")));
      }
      rows.push(row);
    }
    if (this._config.show_stations && this._stationData) {
      const row = el("div", "legend");
      const heading = toggle("stations", row, this._t("stations"));
      const item = entry("#5e35b1", this._t("stations_legend"));
      item.querySelector("i").classList.add("stn-key");
      row.append(heading, item);
      rows.push(row);
    }
    // Eingeklappt nur die Farben der Gefahrenstufen; aufgeklappt die ganze Legende
    const box = el("details", "legend-box");
    box.open = Boolean(this._legendOpen);
    box.addEventListener("toggle", () => { this._legendOpen = box.open; });
    const summary = el("summary");
    const chips = el("span", "chips");
    for (const level of ["1", "2", "3", "4", "5"]) {
      const chip = el("i", Number(level) >= 4 ? "light" : null, level);
      chip.style.background = data.colors[level];
      chip.title = data.danger_names[level];
      chips.append(chip);
    }
    summary.append(el("span", null, this._t("legend")), chips);
    box.append(summary, ...rows);
    return [box];
  }

  // --- Auswahl ------------------------------------------------------------

  _select(regionId, announce = true) {
    if (!this._data.regions[regionId]) return;
    this._selected = regionId;
    this._profile = null;
    this._incident = null;
    this._station = null;
    this._applySelection(announce);
  }

  _selectProfile(profileId) {
    const profile = this._profiles().find((item) => item.id === profileId);
    if (!profile) return;
    this._profile = profileId;
    this._incident = null;
    this._station = null;
    const region = Object.keys(this._data.regions).find(
      (id) => profile.region === id || (profile.region || "").startsWith(`${id}-`)
    );
    if (region) this._selected = region;
    this._applySelection(false);
    this.dispatchEvent(new CustomEvent("profile-selected", { detail: { profile: profileId }, bubbles: true, composed: true }));
  }

  _selectIncident(incidentId) {
    const incident = this._incidents().find((item) => item.id === incidentId);
    if (!incident) return;
    this._incident = incidentId;
    this._profile = null;
    this._station = null;
    const region = Object.keys(this._data.regions).find(
      (id) => incident.region === id || (incident.region || "").startsWith(`${id}-`)
    );
    if (region) this._selected = region;
    this._applySelection(false);
    this.dispatchEvent(new CustomEvent("incident-selected", { detail: { incident: incidentId }, bubbles: true, composed: true }));
  }

  _selectStation(key) {
    const station = this._stations().find((item) => item.key === key);
    if (!station) return;
    this._station = key;
    this._profile = null;
    this._incident = null;
    const region = Object.keys(this._data.regions).find(
      (id) => station.region === id || (station.region || "").startsWith(`${id}-`)
    );
    if (region) this._selected = region;
    this._applySelection(false);
    this.dispatchEvent(new CustomEvent("station-selected", { detail: { station: key }, bubbles: true, composed: true }));
  }

  _applySelection(announce) {
    const data = this._data;
    if (this._map) this._outlineLeaflet(); else if (this._svg) this._outlineOwnMap();
    if (this._config.show_details) {
      const station = this._station && this._stations().find((item) => item.key === this._station);
      const incident = this._incident && this._incidents().find((item) => item.id === this._incident);
      const profile = this._profile && this._profiles().find((item) => item.id === this._profile);
      if (station) this._renderStation(station);
      else if (incident) this._renderIncident(incident);
      else if (profile) this._renderProfile(profile);
      else this._renderDetail(this._selected);
    }
    if (announce) {
      this.dispatchEvent(new CustomEvent("region-selected", { detail: { region: this._selected }, bubbles: true, composed: true }));
    }
    return data;
  }

  _profileChip(profile) {
    const chip = el("button", "chip");
    chip.type = "button";
    const dot = el("i");
    dot.style.background = this._data.stability_colors[profile.stability] || "#f5f5f5";
    chip.append(dot, document.createTextNode(`${profile.date.split(" ")[0]} ${profile.location}`));
    chip.title = this._data.stability_names[profile.stability] || "";
    chip.addEventListener("click", () => this._selectProfile(profile.id));
    return chip;
  }

  _incidentChip(incident) {
    const chip = el("button", "chip");
    chip.type = "button";
    const mark = el("i", "tri");
    mark.style.background = INVOLVEMENT_COLORS[involvement(incident)];
    chip.append(mark, document.createTextNode(`${this._incidentDate(incident, false)} ${incident.location}`));
    chip.addEventListener("click", () => this._selectIncident(incident.id));
    return chip;
  }

  _incidentDate(incident, withTime = true) {
    if (!incident.time) return "";
    const moment = new Date(incident.time);
    if (Number.isNaN(moment.getTime())) return "";
    const lang = (this._data && this._data.language) || "de";
    const exact = withTime && incident.time_accuracy === "exact";
    return moment.toLocaleString(lang === "de" ? "de-AT" : lang, exact
      ? { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }
      : { day: "2-digit", month: "2-digit", year: "numeric" });
  }

  /**
   * Berg-Symbol der Gefahrenstufe: bei einer Höhengrenze oben und unten verschieden gefärbt,
   * mit der Grenze daneben (wie auf lawinen.report).
   */
  _peak(bulletin) {
    const data = this._data;
    const NS = "http://www.w3.org/2000/svg";
    const node = (tag, attrs, text) => {
      const element = document.createElementNS(NS, tag);
      for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, value);
      if (text !== undefined) element.textContent = text;
      return element;
    };
    const fill = (level) => (level === null || level === undefined ? data.no_rating_color : data.colors[String(level)]);
    const ink = (level) => (level >= 4 ? "#fff" : "#111");
    const label = (level) => (level === null || level === undefined ? "–" : String(level));
    const outline = "M3 58 L22 22 L29 29 L38 4 L63 58 Z";
    const id = `lw-peak-${++AvalancheWarningMapCard._peakId}`;

    const svg = node("svg", { viewBox: "0 0 66 62", role: "img" });
    const clip = node("clipPath", { id });
    clip.append(node("path", { d: outline }));
    svg.append(clip);
    const level = bulletin ? bulletin.level : null;
    const split = bulletin && bulletin.bound !== undefined;
    if (split) {
      const shapes = node("g", { "clip-path": `url(#${id})` });
      shapes.append(
        node("rect", { x: 0, y: 0, width: 66, height: 36, fill: fill(bulletin.level_above) }),
        node("rect", { x: 0, y: 36, width: 66, height: 26, fill: fill(bulletin.level_below) }),
      );
      svg.append(
        shapes,
        node("path", { d: outline, fill: "none", stroke: "#111", "stroke-width": 2, "stroke-linejoin": "round" }),
        node("line", { x1: 14.6, y1: 36, x2: 66, y2: 36, stroke: "currentColor", "stroke-width": 2 }),
        node("text", { x: 38, y: 26, fill: ink(bulletin.level_above) }, label(bulletin.level_above)),
        node("text", { x: 33, y: 48, fill: ink(bulletin.level_below) }, label(bulletin.level_below)),
      );
    } else {
      svg.append(
        node("path", { d: outline, fill: fill(level), stroke: "#111", "stroke-width": 2, "stroke-linejoin": "round" }),
        node("text", { x: 33, y: 44, fill: ink(level), style: "font-size:17px" }, label(level)),
      );
    }
    svg.setAttribute("aria-label", bulletin ? bulletin.description || label(level) : label(level));
    const wrap = el("div", "peak");
    wrap.append(svg);
    if (split) wrap.append(el("span", "bound", bulletin.bound));
    return wrap;
  }

  _renderDetail(regionId) {
    const data = this._data;
    const region = data.regions[regionId];
    if (!region) return;
    const bulletin = region.bulletin ? data.bulletins[region.bulletin] : null;
    const level = bulletin ? bulletin.level : null;

    const head = el("div", "head");
    const text = el("div");
    const name = el("div", "name", region.name);
    if (regionId === data.selected) name.append(el("small", null, this._t("home")));
    text.append(name);
    if (bulletin) text.append(el("div", "desc", bulletin.description));
    head.append(this._peak(bulletin), text);

    const nodes = [head];
    const profiles = this._regionProfiles(regionId);
    const profileList = () => {
      if (!profiles.length) return incidentList();
      const list = el("div", "plist");
      const chips = el("div");
      chips.append(...profiles.slice(0, 8).map((profile) => this._profileChip(profile)));
      list.append(el("h4", null, `${this._t("profiles")} (${profiles.length})`), chips);
      return [list, ...incidentList()];
    };
    const incidents = this._regionIncidents(regionId);
    const incidentList = () => {
      if (!incidents.length) return [];
      const list = el("div", "plist");
      const chips = el("div");
      chips.append(...incidents.slice(0, 8).map((incident) => this._incidentChip(incident)));
      list.append(el("h4", null, `${this._t("incidents")} (${incidents.length})`), chips);
      return [list];
    };
    if (!bulletin) {
      nodes.push(el("div", "meta", this._t("no_bulletin")), ...profileList());
      this._els.detail.replaceChildren(...nodes);
      return;
    }
    if (bulletin.headline) nodes.push(el("div", "headline", bulletin.headline));
    if (bulletin.problems.length) {
      const list = el("ul", "problems");
      for (const problem of bulletin.problems) {
        const item = el("li");
        item.append(el("b", null, problem.name), document.createTextNode(` – ${problem.detail}`));
        list.append(item);
      }
      nodes.push(list);
    }
    const meta = el("div", "meta");
    const parts = [];
    if (bulletin.tendency) parts.push(`${this._t("tendency")}: ${bulletin.tendency}`);
    if (bulletin.valid_until && !bulletin.expired) parts.push(`${this._t("valid_until")} ${bulletin.valid_until}`);
    meta.textContent = parts.join(" · ");
    if (bulletin.expired && bulletin.valid_until) {
      if (parts.length) meta.append(document.createTextNode(" · "));
      meta.append(el("span", "warn", `${this._t("expired")} ${bulletin.valid_until}`));
    }
    nodes.push(meta);

    const sections = [
      [this._t("assessment"), bulletin.assessment],
      [this._t("snowpack"), bulletin.snowpack],
      [this._t("weather"), bulletin.weather],
      [this._t("tendency"), bulletin.tendency_text],
    ].filter(([, body]) => body);
    if (sections.length) {
      const details = el("details");
      details.open = Boolean(this._detailsOpen);
      details.addEventListener("toggle", () => { this._detailsOpen = details.open; });
      details.append(el("summary", null, this._t("full_report")));
      for (const [title, body] of sections) {
        details.append(el("h4", null, title), el("p", null, body));
      }
      if (bulletin.source) {
        const source = el("p", "meta");
        source.append(document.createTextNode(`${this._t("source")}: `));
        if (bulletin.url && /^https?:\/\//.test(bulletin.url)) {
          const link = el("a", null, bulletin.source);
          link.href = bulletin.url;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          source.append(link);
        } else {
          source.append(document.createTextNode(bulletin.source));
        }
        details.append(source);
      }
      nodes.push(details);
    }
    nodes.push(...profileList());
    this._els.detail.replaceChildren(...nodes);
  }

  _renderProfile(profile) {
    const data = this._data;
    const nodes = [];
    const region = data.regions[this._selected];
    if (region) {
      const back = el("button", "back", `‹ ${this._t("back")} ${region.name}`);
      back.type = "button";
      back.addEventListener("click", () => this._select(this._selected, false));
      nodes.push(back);
    }

    const head = el("div", "head");
    const badge = el("div", "badge round");
    badge.style.background = data.stability_colors[profile.stability] || "#f5f5f5";
    const text = el("div");
    text.append(
      el("div", "name", profile.location),
      el("div", "desc", `${this._t("profile")} · ${profile.date}`)
    );
    head.append(badge, text);
    nodes.push(head);

    const facts = [];
    if (profile.elevation !== null && profile.elevation !== undefined) facts.push(`${this._t("elevation")} ${profile.elevation} m`);
    if (profile.aspect) facts.push(`${this._t("aspect")} ${profile.aspect}`);
    if (profile.slope !== null && profile.slope !== undefined) facts.push(`${this._t("slope")} ${profile.slope}°`);
    if (profile.snow_height !== null && profile.snow_height !== undefined) facts.push(`${this._t("snow_height")} ${profile.snow_height} cm`);
    const box = el("div", "facts");
    box.append(el("div", null, facts.join(" · ")));
    const stability = el("div");
    stability.append(
      document.createTextNode(`${this._t("stability")}: `),
      el("b", null, data.stability_names[profile.stability] || profile.stability)
    );
    if (profile.tests && profile.tests.length) {
      stability.append(document.createTextNode(` · ${this._t("tests")}: ${profile.tests.join(", ")}`));
    }
    box.append(stability);
    nodes.push(box);

    if (PROFILE_IMAGE.test(profile.image || "")) {
      const link = el("a", "profile-image");
      link.href = profile.image;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.title = this._t("open_profile");
      const image = el("img");
      image.alt = `${this._t("profile")} ${profile.location}`;
      image.loading = "lazy";
      image.referrerPolicy = "no-referrer";
      image.addEventListener("error", () => {
        link.replaceWith(el("div", "meta", this._t("profile_failed")));
      });
      image.src = profile.image;
      link.append(image);
      nodes.push(link);
    }
    this._els.detail.replaceChildren(...nodes);
  }

  _renderIncident(incident) {
    const data = this._data;
    const texts = (key) => this._t(key) || {};
    const nodes = [];
    const region = data.regions[this._selected];
    if (region) {
      const back = el("button", "back", `‹ ${this._t("back")} ${region.name}`);
      back.type = "button";
      back.addEventListener("click", () => this._select(this._selected, false));
      nodes.push(back);
    }

    const head = el("div", "head");
    const badge = el("div", "tri-badge");
    badge.innerHTML = triangleSvg(INVOLVEMENT_COLORS[involvement(incident)]);
    const text = el("div");
    text.append(
      el("div", "name", incident.location || this._t("incident")),
      el("div", "desc", [this._t("incident"), this._incidentDate(incident)].filter(Boolean).join(" · ")),
    );
    head.append(badge, text);
    nodes.push(head);

    const lines = [];
    const known = (value) => value && value !== "unknown";
    const avalanche = [];
    if (known(incident.type)) avalanche.push(texts("types")[incident.type] || incident.type);
    if (known(incident.size)) avalanche.push(`${this._t("size")} ${texts("sizes")[incident.size] || incident.size}`);
    if (known(incident.trigger)) avalanche.push(`${this._t("trigger")}: ${texts("triggers")[incident.trigger] || incident.trigger}`);
    if (avalanche.length) lines.push(avalanche.join(" · "));
    const terrain = [];
    if (incident.elevation !== null && incident.elevation !== undefined) terrain.push(`${this._t("elevation")} ${incident.elevation} m`);
    if (incident.aspect) terrain.push(`${this._t("aspect")} ${incident.aspect}`);
    if (incident.incline !== null && incident.incline !== undefined) terrain.push(`${this._t("slope")} ${incident.incline}°`);
    if (terrain.length) lines.push(terrain.join(" · "));
    const level = DANGER_LEVELS[incident.danger];
    if (level) lines.push(`${this._t("danger")}: ${level} – ${data.danger_names[String(level)]}`);
    if (incident.involved) {
      const persons = [`${incident.involved} ${this._t("involved")}`];
      if (incident.fully_buried) persons.push(`${incident.fully_buried} ${this._t("fully_buried")}`);
      if (incident.partly_buried) persons.push(`${incident.partly_buried} ${this._t("partly_buried")}`);
      if (incident.injured) persons.push(`${incident.injured} ${this._t("injured")}`);
      if (incident.fatalities) persons.push(`${incident.fatalities} ${this._t("killed")}`);
      lines.push(`${this._t("persons")}: ${persons.join(", ")}`);
    }
    if (lines.length) {
      const box = el("div", "facts");
      box.append(...lines.map((line) => el("div", null, line)));
      nodes.push(box);
    }
    if (incident.comment) nodes.push(el("div", "comment", incident.comment));

    const photos = (incident.photos || []).filter((url) => INCIDENT_PHOTO.test(url)).slice(0, 6);
    if (photos.length) {
      const grid = el("div", "photos");
      const alt = `${this._t("photos")} ${incident.location}`;
      photos.forEach((url, index) => {
        // Die Adressen liefern die Bilder als Download: deshalb in der Karte groß zeigen statt verlinken
        const button = el("button");
        button.type = "button";
        button.title = this._t("open_photo");
        button.setAttribute("aria-label", this._t("open_photo"));
        const image = el("img");
        image.alt = alt;
        image.loading = "lazy";
        image.referrerPolicy = "no-referrer";
        image.addEventListener("error", () => button.remove());
        image.src = url;
        button.append(image);
        button.addEventListener("click", () => this._showPhoto(photos, index, alt));
        grid.append(button);
      });
      nodes.push(grid);
    }

    if (incident.source || INCIDENT_PAGE.test(incident.url || "")) {
      const source = el("div", "meta");
      source.append(document.createTextNode(`${this._t("source")}: `));
      const name = incident.source || new URL(incident.url).host;
      if (INCIDENT_PAGE.test(incident.url || "")) {
        const link = el("a", null, name);
        link.href = incident.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        source.append(link);
      } else {
        source.append(document.createTextNode(name));
      }
      nodes.push(source);
    }
    this._els.detail.replaceChildren(...nodes);
  }

  _renderStation(station) {
    const data = this._data;
    const nodes = [];
    const region = data.regions[this._selected];
    if (region) {
      const back = el("button", "back", `‹ ${this._t("back")} ${region.name}`);
      back.type = "button";
      back.addEventListener("click", () => this._select(this._selected, false));
      nodes.push(back);
    }
    const head = el("div", "head");
    const snow = stationValue(station, "snow_depth");
    const badge = el("div", "stn-badge", snow === null ? "–" : `${snow}`);
    const text = el("div");
    const desc = [this._t("station")];
    if (station.elevation !== null && station.elevation !== undefined) desc.push(`${station.elevation} m`);
    text.append(el("div", "name", station.name), el("div", "desc", desc.join(" · ")));
    head.append(badge, text);
    nodes.push(head);

    const lines = [];
    if (snow !== null) {
      const changes = ["snow_change_24h", "snow_change_72h"]
        .map((key) => [key, stationValue(station, key)])
        .filter(([, value]) => value !== null)
        .map(([key, value]) => `${this._t(`st_${key}`)} ${Number(value) > 0 ? "+" : ""}${value} cm`);
      lines.push(`${this._t("st_snow_depth")}: ${snow} cm${changes.length ? ` (${changes.join(", ")})` : ""}`);
    }
    const temp = stationValue(station, "air_temperature", 1);
    if (temp !== null) lines.push(`${this._t("st_air_temperature")}: ${temp} °C`);
    const surface = stationValue(station, "surface_temperature", 1);
    if (surface !== null) lines.push(`${this._t("st_surface_temperature")}: ${surface} °C`);
    const wind = stationValue(station, "wind_speed");
    if (wind !== null) {
      const gust = stationValue(station, "wind_gust");
      const direction = station.values.wind_direction;
      const compass = direction === null || direction === undefined ? null
        : ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][Math.round(Number(direction) / 45) % 8];
      const aspects = this._t("aspects") || {};
      lines.push(`${this._t("st_wind_speed")}: ${[compass && (aspects[compass] || compass), `${wind} km/h`].filter(Boolean).join(" ")}`
        + (gust !== null ? `, ${this._t("st_wind_gust")} ${gust} km/h` : ""));
    }
    const humidity = stationValue(station, "humidity");
    if (humidity !== null) lines.push(`${this._t("st_humidity")}: ${humidity} %`);
    const precipitation = stationValue(station, "precipitation_24h", 1);
    if (precipitation !== null) lines.push(`${this._t("st_precipitation_24h")}: ${precipitation} mm`);
    if (lines.length) {
      const box = el("div", "facts");
      box.append(...lines.map((line) => el("div", null, line)));
      nodes.push(box);
    }
    const meta = el("div", "meta");
    const moment = station.time ? new Date(station.time) : null;
    if (moment && !Number.isNaN(moment.getTime())) {
      meta.append(document.createTextNode(`${this._t("st_measured")}: ${moment.toLocaleString(((this._data && this._data.language) || "de") === "de" ? "de-AT" : this._data.language, {
        day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}`));
    }
    if (station.operator) {
      if (meta.childNodes.length) meta.append(document.createTextNode(" · "));
      meta.append(document.createTextNode(`${this._t("operator")}: `));
      if (STATION_LINK.test(station.link || "")) {
        const link = el("a", null, station.operator);
        link.href = station.link;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        meta.append(link);
      } else {
        meta.append(document.createTextNode(station.operator));
      }
    }
    if (meta.childNodes.length) nodes.push(meta);
    this._els.detail.replaceChildren(...nodes);
  }

  // --- Karte mit Hintergrund (Leaflet) -----------------------------------

  _renderLeaflet({ L, css }, mode) {
    const data = this._data;
    const els = this._els;
    if (!this._map || this._mapMode !== mode) {
      if (this._map) this._map.remove();
      if (this._observer) this._observer.disconnect();
      this._svg = null;
      els.leafletStyle.textContent = css;
      const holder = el("div", "lmap");
      els.map.replaceChildren(holder);
      const basemap = BASEMAPS[mode];
      // Am Handy scrollt ein Finger die Seite; verschoben wird erst nach dem Hineinzoomen
      this._touch = Boolean(L.Browser.mobile && L.Browser.touch);
      const map = L.map(holder, {
        zoomControl: false,
        zoomSnap: 0.25,
        zoomDelta: 0.5,
        wheelPxPerZoomLevel: 90,
        minZoom: basemap.minZoom,
        maxZoom: basemap.maxZoom,
        maxBoundsViscosity: 0.8,
        dragging: !this._touch,
      });
      map.attributionControl.setPrefix(false);
      L.tileLayer(basemap.url, {
        minZoom: basemap.minZoom,
        maxZoom: basemap.maxZoom,
        maxNativeZoom: basemap.maxNativeZoom,
        attribution: basemap.attribution,
        ...(basemap.referrerPolicy ? { referrerPolicy: basemap.referrerPolicy } : {}),
      }).addTo(map);
      const renderers = {};
      const panes = [["regions", 410], ["outline", 420], ["labels", 430], ["profiles", 440], ["home", 442], ["stations", 445], ["incidents", 450]];
      for (const [name, zIndex] of panes) {
        map.createPane(name).style.zIndex = zIndex;
        if (!["labels", "incidents", "stations"].includes(name)) renderers[name] = L.svg({ pane: name, padding: 0.5 });
      }
      this._map = map;
      this._mapMode = mode;
      this._L = L;
      this._renderers = renderers;
      this._applyLayerVisibility();
      this._layers = null;
      this._bounds = null;
      this._moved = false;
      this._fitZoom = null;
      this._hasView = false;

      els.map.append(this._controls({
        zoomIn: () => map.zoomIn(1),
        zoomOut: () => map.zoomOut(1),
        reset: () => this._fit(true),
      }));
      map.on("zoomend", () => this._afterZoom());
      map.on("moveend", () => { if (!this._fitting) this._moved = true; });
      this._observer = new ResizeObserver(() => {
        if (!this._map) return;
        this._fitting = true;
        this._map.invalidateSize({ animate: false });
        this._fitting = false;
        if (!this._moved) this._fit(false);
      });
      this._observer.observe(holder);
    }
    this._drawLeaflet();
  }

  /** Regionen, Zahlen und Schneeprofile neu einzeichnen; der Ausschnitt bleibt stehen. */
  _drawLeaflet() {
    const L = this._L;
    const map = this._map;
    const data = this._data;
    if (this._layers) {
      for (const layer of [...this._layers.all, ...this._layers.incidentLayers, ...this._layers.stationLayers]) layer.remove();
    }
    const layers = {
      all: [], labels: [], regions: {}, profiles: {}, outline: [], incidents: {}, incidentLayers: [], stations: {}, stationLayers: [],
    };
    this._layers = layers;
    const touch = this._touch;

    const bounds = L.latLngBounds([]);
    for (const [regionId, shape] of Object.entries(data.shapes)) {
      const region = data.regions[regionId];
      if (!region) continue;
      const level = region.level;
      const rated = level !== null && level !== undefined;
      const polygon = L.polygon(shape.polygons, {
        pane: "regions",
        renderer: this._renderers.regions,
        color: "#4a4a4a",
        weight: 1,
        fillColor: rated ? data.colors[String(level)] : data.no_rating_color,
        fillOpacity: rated ? 0.72 : 0.4,
        bubblingMouseEvents: false,
      });
      polygon.on("click", () => this._select(regionId));
      if (!touch) polygon.bindTooltip(el("span", null, region.name), { sticky: true, direction: "top", offset: [0, -6] });
      polygon.addTo(map);
      layers.all.push(polygon);
      layers.regions[regionId] = polygon;
      bounds.extend(polygon.getBounds());
      if (level) {
        const label = L.marker(shape.label, {
          pane: "labels",
          interactive: false,
          keyboard: false,
          icon: L.divIcon({ className: `lvl${level >= 4 ? " dark" : ""}`, html: String(level), iconSize: [20, 20] }),
        }).addTo(map);
        layers.all.push(label);
        layers.labels.push([label, polygon]);
      }
    }

    // Älteste zuerst, damit die neuesten Profile oben liegen
    for (const profile of [...this._profiles()].reverse()) {
      const marker = L.circleMarker([profile.lat, profile.lon], {
        pane: "profiles",
        renderer: this._renderers.profiles,
        radius: 7,
        color: "#111",
        weight: 1.5,
        fillColor: data.stability_colors[profile.stability] || "#f5f5f5",
        fillOpacity: 1,
        bubblingMouseEvents: false,
      });
      marker.on("click", () => this._selectProfile(profile.id));
      // Als Element, damit Text aus den Daten nicht als HTML gelesen wird
      if (!touch) marker.bindTooltip(el("span", null, `${profile.location} · ${profile.date}`), { direction: "top", offset: [0, -8] });
      marker.addTo(map);
      layers.all.push(marker);
      layers.profiles[profile.id] = marker;
    }

    const config = this._hass && this._hass.config;
    if (config && bounds.isValid() && bounds.contains([config.latitude, config.longitude])) {
      const home = L.circleMarker([config.latitude, config.longitude], {
        pane: "home",
        renderer: this._renderers.home,
        radius: 4.5,
        color: "#fff",
        weight: 2,
        fillColor: "#0288d1",
        fillOpacity: 1,
        interactive: false,
      }).addTo(map);
      layers.all.push(home);
    }

    this._drawIncidents();
    this._drawStations();

    const changed = !this._bounds || !this._bounds.equals(bounds);
    this._bounds = bounds;
    if (changed) {
      this._moved = false;
      const size = map.getSize();
      // Seitenverhältnis des Gebiets (in der Kartenprojektion), in vernünftigen Grenzen
      const nw = map.options.crs.project(bounds.getNorthWest());
      const se = map.options.crs.project(bounds.getSouthEast());
      const ratio = Math.min(1.9, Math.max(1.05, (se.x - nw.x) / Math.max(1, nw.y - se.y)));
      map.getContainer().style.aspectRatio = String(ratio);
      if (size.x) map.invalidateSize({ animate: false });
      this._fit(false);
    } else {
      this._afterZoom();
    }
  }

  /** Lawinenereignisse als Dreiecke; ändert den Ausschnitt nicht. */
  _drawIncidents() {
    const L = this._L;
    const layers = this._layers;
    for (const layer of layers.incidentLayers) layer.remove();
    layers.incidentLayers = [];
    layers.incidents = {};
    // Älteste zuerst, damit die neuesten oben liegen
    for (const incident of [...this._incidents()].reverse()) {
      const marker = L.marker([incident.lat, incident.lon], {
        pane: "incidents",
        keyboard: false,
        icon: L.divIcon({ className: "inc", html: triangleSvg(INVOLVEMENT_COLORS[involvement(incident)]),
                          iconSize: [18, 16], iconAnchor: [9, 11] }),
        bubblingMouseEvents: false,
      });
      marker.on("click", () => this._selectIncident(incident.id));
      if (!this._touch) {
        const label = [incident.location, this._incidentDate(incident, false)].filter(Boolean).join(" · ");
        marker.bindTooltip(el("span", null, label), { direction: "top", offset: [0, -10] });
      }
      marker.addTo(this._map);
      layers.incidentLayers.push(marker);
      layers.incidents[incident.id] = marker;
    }
    this._outlineIncidents();
  }

  /** Messstationen mit ihrer Schneehöhe; ändert den Ausschnitt nicht. */
  _drawStations() {
    const L = this._L;
    const layers = this._layers;
    for (const layer of layers.stationLayers) layer.remove();
    layers.stationLayers = [];
    layers.stations = {};
    for (const station of this._stations()) {
      const html = el("span", null, stationValue(station, "snow_depth"));
      const marker = L.marker([station.lat, station.lon], {
        pane: "stations",
        keyboard: false,
        icon: L.divIcon({ className: "stn", html, iconSize: [34, 16] }),
        bubblingMouseEvents: false,
      });
      marker.on("click", () => this._selectStation(station.key));
      if (!this._touch) {
        const label = [station.name, station.elevation !== null && station.elevation !== undefined ? `${station.elevation} m` : null]
          .filter(Boolean).join(" · ");
        marker.bindTooltip(el("span", null, label), { direction: "top", offset: [0, -8] });
      }
      marker.addTo(this._map);
      layers.stationLayers.push(marker);
      layers.stations[station.key] = marker;
    }
    this._outlineStations();
    this._afterZoom();
  }

  _outlineStations() {
    if (!this._layers) return;
    for (const [key, marker] of Object.entries(this._layers.stations)) {
      const active = key === this._station;
      const element = marker.getElement();
      if (element) element.classList.toggle("active", active);
      marker.setZIndexOffset(active ? 1000 : 0);
    }
  }

  _outlineIncidents() {
    if (!this._layers) return;
    for (const [incidentId, marker] of Object.entries(this._layers.incidents)) {
      const active = incidentId === this._incident;
      const element = marker.getElement();
      if (element) element.classList.toggle("active", active);
      marker.setZIndexOffset(active ? 1000 : 0);
    }
  }

  _fit(force) {
    const map = this._map;
    if (!map || !this._bounds || !this._bounds.isValid()) return;
    this._fitting = true;
    map.invalidateSize({ animate: false });
    if (map.getSize().x > 0) {
      map.setMaxBounds(null);
      map.setMinZoom(BASEMAPS[this._mapMode].minZoom);
      map.fitBounds(this._bounds, { padding: [6, 6], animate: false });
      this._fitZoom = map.getZoom();
      map.setMinZoom(Math.max(BASEMAPS[this._mapMode].minZoom, this._fitZoom - 1));
      map.setMaxBounds(this._bounds.pad(0.5));
      this._hasView = true;
    } else if (!this._hasView) {
      // Noch ohne Größe (nicht eingehängt oder ausgeblendet): vorläufiger Ausschnitt, damit die
      // Karte gezeichnet werden kann. Passend eingestellt wird, sobald sie sichtbar ist.
      map.setView(this._bounds.getCenter(), BASEMAPS[this._mapMode].minZoom, { animate: false });
      this._hasView = true;
    }
    this._fitting = false;
    if (force) this._moved = false;
    this._afterZoom();
  }

  _afterZoom() {
    const map = this._map;
    if (!map || !this._layers) return;
    // Ohne Größe (noch nicht eingehängt oder ausgeblendet) hat die Karte keinen Ausschnitt:
    // der wird gesetzt, sobald sie sichtbar ist (ResizeObserver).
    if (this._fitZoom === null) return;
    const zoom = map.getZoom();
    const zoomed = zoom > this._fitZoom + 0.1;
    if (this._touch) {
      if (zoomed) map.dragging.enable(); else map.dragging.disable();
    }
    if (this._buttons) {
      this._buttons.in.disabled = zoom >= map.getMaxZoom();
      this._buttons.out.disabled = zoom <= map.getMinZoom();
      this._buttons.reset.disabled = !this._moved && !zoomed;
    }
    // Weit herausgezoomt sind die Stationen nur Punkte, sonst überdecken sie die Karte
    map.getContainer().classList.toggle("compact", zoom < 8.5);
    // Die Zahl nur zeigen, wenn die Region am Bildschirm groß genug ist
    for (const [label, polygon] of this._layers.labels) {
      const box = polygon.getBounds();
      const a = map.latLngToContainerPoint(box.getNorthWest());
      const b = map.latLngToContainerPoint(box.getSouthEast());
      const element = label.getElement();
      if (element) element.style.display = Math.min(b.x - a.x, b.y - a.y) >= 26 ? "" : "none";
    }
  }

  _outlineLeaflet() {
    const L = this._L;
    const data = this._data;
    const layers = this._layers;
    for (const layer of layers.outline) layer.remove();
    layers.outline = [];
    const add = (regionId, options) => {
      const shape = data.shapes[regionId];
      if (!shape) return;
      const outline = L.polygon(shape.polygons, {
        pane: "outline", renderer: this._renderers.outline, fill: false, interactive: false, lineJoin: "round", ...options,
      }).addTo(this._map);
      layers.outline.push(outline);
      layers.all.push(outline);
    };
    if (data.selected !== this._selected) add(data.selected, { color: "#111", weight: 2, dashArray: "6 4" });
    add(this._selected, { color: "#fff", weight: 6, opacity: 0.85, className: "selected-halo" });
    add(this._selected, { color: "#111", weight: 3, className: "selected" });
    for (const [profileId, marker] of Object.entries(layers.profiles)) {
      const active = profileId === this._profile;
      marker.setStyle({ weight: active ? 3.5 : 1.5 });
      marker.setRadius(active ? 10 : 7);
      if (active) marker.bringToFront();
    }
    this._outlineIncidents();
    this._outlineStations();
  }

  // --- Selbst gezeichnete Karte (ohne Kartendienst) ----------------------

  _renderOwnMap() {
    const data = this._data;
    const els = this._els;
    if (this._map) {
      this._map.remove();
      this._map = null;
      this._mapMode = null;
      this._layers = null;
    }
    if (this._observer) this._observer.disconnect();
    els.leafletStyle.textContent = "";
    const holder = el("div");
    // Das SVG erzeugt die eigene Integration; Regionsnamen darin sind maskiert.
    holder.innerHTML = data.svg;
    const svg = holder.querySelector("svg");
    svg.classList.add("own");
    this._svg = svg;

    const box = svg.getAttribute("viewBox").split(/\s+/).map(Number);
    const base = { x: box[0], y: box[1], w: box[2], h: box[3] };
    const keepView = this._view && this._base && this._base.w === base.w && this._base.h === base.h;
    this._base = base;
    if (!keepView) this._view = { ...base };

    this._overlay = document.createElementNS("http://www.w3.org/2000/svg", "g");
    svg.querySelector("g.r").after(this._overlay);
    els.map.replaceChildren(svg, this._controls({
      zoomIn: () => this._zoomBy(1.6),
      zoomOut: () => this._zoomBy(1 / 1.6),
      reset: () => this._setView({ ...this._base }),
    }));
    this._attachGestures(svg);
    this._applyView();
  }

  _regionPath(regionId) {
    for (const path of this._svg.querySelectorAll("path[data-region]")) {
      if (path.dataset.region === regionId) return path;
    }
    return null;
  }

  _outlineOwnMap() {
    const data = this._data;
    const outline = (regionId, className) => {
      const source = this._regionPath(regionId);
      if (!source) return null;
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", source.getAttribute("d"));
      path.setAttribute("class", className);
      return path;
    };
    const outlines = [];
    if (data.selected !== this._selected) outlines.push(outline(data.selected, "home"));
    outlines.push(outline(this._selected, "selected-halo"), outline(this._selected, "selected"));
    this._overlay.replaceChildren(...outlines.filter(Boolean));
  }

  get _zoom() {
    return this._base.w / this._view.w;
  }

  _setView(view) {
    const base = this._base;
    const w = Math.min(base.w, Math.max(base.w / MAX_ZOOM, view.w));
    const h = w * (base.h / base.w);
    const x = Math.min(base.x + base.w - w, Math.max(base.x, view.x));
    const y = Math.min(base.y + base.h - h, Math.max(base.y, view.y));
    this._view = { x, y, w, h };
    this._applyView();
  }

  _applyView() {
    const v = this._view;
    this._svg.setAttribute("viewBox", `${v.x} ${v.y} ${v.w} ${v.h}`);
    const zoomed = this._zoom > 1.001;
    this._svg.classList.toggle("zoomed", zoomed);
    if (this._buttons) {
      this._buttons.in.disabled = this._zoom >= MAX_ZOOM - 0.001;
      this._buttons.out.disabled = !zoomed;
      this._buttons.reset.disabled = !zoomed;
    }
  }

  /** Bildschirmpunkt -> Kartenkoordinate im aktuellen Ausschnitt. */
  _toMap(clientX, clientY) {
    const rect = this._svg.getBoundingClientRect();
    return {
      x: this._view.x + ((clientX - rect.left) / rect.width) * this._view.w,
      y: this._view.y + ((clientY - rect.top) / rect.height) * this._view.h,
    };
  }

  _zoomAt(factor, clientX, clientY) {
    const zoom = Math.min(MAX_ZOOM, Math.max(1, this._zoom * factor));
    const anchor = this._toMap(clientX, clientY);
    const w = this._base.w / zoom;
    const h = this._base.h / zoom;
    const rect = this._svg.getBoundingClientRect();
    this._setView({
      x: anchor.x - ((clientX - rect.left) / rect.width) * w,
      y: anchor.y - ((clientY - rect.top) / rect.height) * h,
      w,
      h,
    });
  }

  _zoomBy(factor) {
    const rect = this._svg.getBoundingClientRect();
    this._zoomAt(factor, rect.left + rect.width / 2, rect.top + rect.height / 2);
  }

  _attachGestures(svg) {
    this._pointers.clear();
    this._gesture = null;

    svg.addEventListener("wheel", (event) => {
      event.preventDefault();
      this._zoomAt(event.deltaY < 0 ? 1.25 : 0.8, event.clientX, event.clientY);
    }, { passive: false });

    svg.addEventListener("dblclick", (event) => {
      event.preventDefault();
      this._zoomAt(2, event.clientX, event.clientY);
    });

    svg.addEventListener("pointerdown", (event) => {
      if (event.pointerType === "mouse" && event.button !== 0) return;
      this._pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
      if (this._pointers.size === 1) {
        this._gesture = { startX: event.clientX, startY: event.clientY, moved: false, pinch: false };
      } else if (this._gesture) {
        this._gesture.pinch = true;
        this._gesture.moved = true;
      }
      try { svg.setPointerCapture(event.pointerId); } catch (err) { /* nicht entscheidend */ }
    });

    svg.addEventListener("pointermove", (event) => {
      const previous = this._pointers.get(event.pointerId);
      if (!previous || !this._gesture) return;
      const rect = svg.getBoundingClientRect();

      if (this._pointers.size >= 2) {
        const before = [...this._pointers.values()];
        this._pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
        const after = [...this._pointers.values()];
        const distance = (points) => Math.hypot(points[0].x - points[1].x, points[0].y - points[1].y);
        const middle = (points) => ({ x: (points[0].x + points[1].x) / 2, y: (points[0].y + points[1].y) / 2 });
        const from = distance(before);
        const to = distance(after);
        const center = middle(after);
        const old = middle(before);
        if (from > 0 && to > 0) this._zoomAt(to / from, center.x, center.y);
        this._setView({
          ...this._view,
          x: this._view.x - ((center.x - old.x) / rect.width) * this._view.w,
          y: this._view.y - ((center.y - old.y) / rect.height) * this._view.h,
        });
        return;
      }

      const gesture = this._gesture;
      if (!gesture.moved && Math.hypot(event.clientX - gesture.startX, event.clientY - gesture.startY) > CLICK_TOLERANCE) {
        gesture.moved = true;
      }
      // Nicht vergrößert: ein Finger scrollt die Seite, die Karte bleibt stehen.
      if (gesture.moved && this._zoom > 1.001) {
        svg.classList.add("dragging");
        this._setView({
          ...this._view,
          x: this._view.x - ((event.clientX - previous.x) / rect.width) * this._view.w,
          y: this._view.y - ((event.clientY - previous.y) / rect.height) * this._view.h,
        });
      }
      this._pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    });

    const finish = (event, cancelled) => {
      if (!this._pointers.has(event.pointerId)) return;
      this._pointers.delete(event.pointerId);
      const gesture = this._gesture;
      if (this._pointers.size === 0) {
        this._gesture = null;
        svg.classList.remove("dragging");
        if (gesture && !gesture.moved && !cancelled) {
          const target = this.shadowRoot.elementFromPoint(event.clientX, event.clientY);
          const path = target && target.closest ? target.closest("path[data-region]") : null;
          if (path) this._select(path.dataset.region);
        }
      }
    };
    svg.addEventListener("pointerup", (event) => finish(event, false));
    svg.addEventListener("pointercancel", (event) => finish(event, true));
  }
}

if (!customElements.get("avalanche-warning-map-card")) {
  AvalancheWarningMapCard._peakId = 0;
  customElements.define("avalanche-warning-map-card", AvalancheWarningMapCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "avalanche-warning-map-card",
    name: "Avalanche Warning (EAWS) – Gefahrenkarte",
    description: "Interaktive Karte der Lawinen-Gefahrenstufen mit Schneeprofilen und Lawinenereignissen: Region antippen für den Bericht.",
    preview: false,
    documentationURL: "https://github.com/Schleifmaschine/Avalanche-Warning-EAWS",
  });
}
