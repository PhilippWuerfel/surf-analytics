# Public/Shared Surf Spots

## Context

Users erstellen oft den gleichen Spot (z.B. Zurriola) mit leicht unterschiedlichen Koordinaten -> redundante Weather API calls, kein Starter-Set fuer neue User. Ziel: Admin-freigegebene public spots fuer alle User, private Spots fuer persoenliche Locations.

## Komplexitaet: MEDIUM-LARGE

Kern: SurfSpot bekommt `visibility` Feld, best_* Felder wandern komplett zu neuem `UserSurfSpotPreferences` Model, `SurfSpotSessionStats` wird per-User. Alle existierenden Spots starten als `private`, Daten werden migriert.

---

## Status: IMPLEMENTIERT

Alle unten beschriebenen Aenderungen sind umgesetzt und getestet. Dieser Plan dokumentiert den finalen Zustand.

---

## Model-Aenderungen

### 1. SurfSpot

**Neue Felder:**
```python
VISIBILITY_CHOICES = [
    ("private", "Private"),
    ("public", "Public"),
]
visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default="private")
```

**Felder entfernt** (gewandert zu UserSurfSpotPreferences):
- best_sea_level_min, best_sea_level_max, best_sea_level_any
- best_tide
- best_swell_direction_min/max, best_swell_size_min/max, best_swell_wave_period_min/max
- best_wind_direction_min/max, best_wind_speed_min/max

**lat/lon mandatory:**
- `latitude` und `longitude`: `null=True, blank=True` entfernt
- Spots ohne Koordinaten existierten nicht, Migration war clean

**Methoden entfernt** (gewandert zu UserSurfSpotPreferences):
- `is_swell_direction_in_range()`, `is_wind_direction_in_range()`
- `is_swell_size_in_range()`, `is_wind_speed_in_range()`
- `is_swell_wave_period_in_range()`

**UniqueConstraints (final):**
```python
class Meta:
    constraints = [
        # Private spots: eindeutiger Name pro User
        models.UniqueConstraint(
            fields=["name", "created_by"],
            condition=Q(visibility="private"),
            name="unique_spot_name_per_user",
        ),
        # Public spots: eindeutiger Name + Koordinaten
        models.UniqueConstraint(
            fields=["name", "latitude", "longitude"],
            condition=Q(visibility="public"),
            name="unique_public_spot",
        ),
    ]
```

**Nicht implementiert:** `unique_coordinates_global` — zu restriktiv, verschiedene Spots koennen theoretisch gleiche Koordinaten haben.

### 2. UserSurfSpotPreferences (neu)

Alle best_* Felder 1:1 von SurfSpot uebernommen, plus Helper-Methoden (`is_*_in_range()`, `get_units()`, `get_as_imperial()`). `unique_together = ["user", "spot"]`.

### 3. SurfSpotSessionStats

OneToOne -> ForeignKey + User. `unique_together = ["spot", "user"]`.

---

## View-Aenderungen

### spot_list / spot_map
- Query: `SurfSpot.objects.filter(Q(created_by=user) | Q(visibility="public"))`
- Filter: Visibility-Filter (Private/Public/All) via Alpine.js client-side filtering
- Private Spots: Lock-Icon in Map-Popup und List-Badge

### spot_detail
- Zugriff: `spot.created_by == user` ODER `spot.visibility == "public"`
- best_* Anzeige: aus `UserSurfSpotPreferences` geladen
- Sessions/Charts: nur eigene Sessions des Users
- **Insights tab**: "My Optimal Conditions" mit HTMX inline-editing (AnglePicker + Preference-Felder)

### spot_edit
- Private spots: nur Owner
- Public spots: nur Admins (`is_staff`)
- Nur Spot-Metadaten (Name, Region, Country, Description, Break Type)
- Keine Preference-Felder — Preferences werden ausschliesslich ueber Insights-Tab verwaltet

### spot_create
- Default `visibility="private"`, `visibility="public"` nur via Django Admin
- Nur Spot-Metadaten + Location (interaktive Karte)
- Keine Preference-Felder — User setzt Preferences nach Erstellung ueber Insights-Tab

### spot_preferences_edit
- Volle Preferences-Seite (alle Felder: Richtung, Groesse, Periode, Wind, Tide, Sea Level)
- Nutzt zentrales AnglePicker-Include

### HTMX Preferences (NEU)
- `spots/<int:spot_id>/preferences/partial/` — GET: Display/Edit-Partial je nach `?edit=1`
- `spots/<int:spot_id>/preferences/save/` — POST: Speichert Preferences, gibt Display-Partial zurueck
- `spots/<int:spot_id>/preferences/suggest/` — Berechnet Vorschlaege aus Session-Wetterdaten (P10-P90)

---

## AnglePicker Zentralisierung

### Zentrales Include: `surf/templates/surf/includes/angle_picker.html`

Wiederverwendbares Django-Include mit Parametern via `{% include ... with %}`:
- `ap_map_id` — eindeutige DOM-ID
- `ap_lat`, `ap_lng` — Kartenmitte
- `ap_mode` — `"editable"` oder `"readonly"`
- `ap_swell_min/max`, `ap_wind_min/max` — initiale Winkel (nullable)
- `ap_opt_in` — "true" zeigt Opt-in-Buttons statt sofortiger Wedges
- `ap_map_height`, `ap_show_marker`, `ap_spot_name` — optionale Parameter

Dispatcht `anglepicker:update` CustomEvent fuer Parent-Templates. Speichert Instanz auf `window[mapId + '_picker']`.

### Nutzung in Templates:
- `spot_preferences_edit.html` — Include mit `ap_mode="editable"`
- `spot_detail.html` — Eigene JS-Logik fuer insightsMap (readonly, switches to editable via HTMX partial)

**Nicht mehr genutzt** in `spot_create.html` und `spot_edit.html` — AnglePicker wurde entfernt, Preferences werden ausschliesslich ueber Insights-Tab verwaltet.

### Leaflet Legend Control
`LeafletAnglePicker` (angle-picker.js) enthaelt eine eingebaute Leaflet L.Control Legend (bottomright). Zeigt automatisch Swell/Wind Labels mit Farben wenn Windows hinzugefuegt werden. Keine separate HTML-Legend noetig.

---

## Auto-Derive Preferences (NEU)

### Service: `derive_spot_preferences()` in `surf/services.py`

Portiert aus `prototypes/analysis/notebooks/22_recommendation_derive_spot_preferences.ipynb`.

- Sammelt WeatherData zu User-Sessions am Spot
- Minimum 5 Sessions erforderlich
- **Circular Percentile** (P10-P90): Kleinster Bogen der 80% der Daten enthaelt + 15° Toleranz
- **Linear Percentile** (P10-P90): Fuer Groesse/Periode/Geschwindigkeit + 15% Toleranz
- Gibt Dict mit Vorschlagswerten zurueck, oder None bei <5 Sessions
- **Nicht abgeleitet**: Tide, Sea Level (unzuverlaessige Daten per ADR-007)

### CTA-Logik im Insights-Tab (mutually exclusive):
- **Keine Preferences, <5 Sessions**: "Set Your Optimal Conditions" Button → oeffnet Edit-Partial
- **Keine Preferences, >=5 Sessions**: "Auto-suggest from X Sessions" Button → berechnet Vorschlaege, oeffnet Edit-Partial mit vorausgefuellten Werten
- **Preferences vorhanden**: Kompakte Anzeige + kleiner "Edit" Link

User muss in allen Faellen explizit speichern.

---

## Coordinate-Checks entfernt

`weather/tasks.py`: Coordinate-Checks in `fetch_forecast_for_spot` und `analyze_historical_data_gaps` entfernt — lat/lon sind jetzt mandatory, Checks waren redundant.

---

## Betroffene Dateien

| Datei | Aenderung |
|-------|-----------|
| `surf/models.py` | visibility, best_* entfernt, lat/lon mandatory, UserSurfSpotPreferences, SurfSpotSessionStats per-User |
| `surf/views.py` | Query-Logik, Permission-Checks, Preferences-CRUD, HTMX-Partials, Suggest-Endpoint |
| `surf/services.py` | Chart-Data aus Preferences, `derive_spot_preferences()` |
| `surf/forms.py` | best_* aus Spot-Forms, neues UserSurfSpotPreferencesForm |
| `surf/tasks.py` | `update_spot_session_stats` pro User |
| `surf/urls.py` | Preferences-Edit, HTMX-Partial, Save, Suggest URLs |
| `surf/admin.py` | visibility Admin-Aktion, UserSurfSpotPreferences Admin |
| `surf/templates/surf/spot_create.html` | Nur Spot-Metadaten + Location (AnglePicker entfernt) |
| `surf/templates/surf/spot_edit.html` | Nur Spot-Metadaten (AnglePicker entfernt) |
| `theme/static/js/angle-picker.js` | LeafletAnglePicker mit eingebauter L.Control Legend |
| `surf/templates/surf/spot_detail.html` | HTMX Partial fuer Preferences, prefs statt spot.best_* |
| `surf/templates/surf/spot_preferences_edit.html` | Zentrales AnglePicker-Include |
| `surf/templates/surf/includes/angle_picker.html` | NEU: Zentrales AnglePicker-Widget |
| `surf/templates/surf/includes/spot_preferences_partial.html` | NEU: HTMX Display/Edit Partial |
| `surf/templates/surf/includes/spot_filter_toolbar.html` | Visibility-Filter |
| `surf/templates/surf/spot_map.html` | Lock-Icon, Visibility-Filter |
| `weather/tasks.py` | Coordinate-Checks entfernt |
| `weather/context_processors.py` | `UserSurfSpotPreferences.get_units()` |
| `surf/tests.py` | Tests fuer Preferences, HTMX-Views, Derive, AnglePicker |

---

## Migration-Strategie (ausgefuehrt)

1. UserSurfSpotPreferences erstellt
2. Datenmigration: best_* von SurfSpot nach UserSurfSpotPreferences
3. best_* Felder von SurfSpot entfernt
4. visibility Feld hinzugefuegt
5. lat/lon mandatory gemacht
6. UniqueConstraints aktualisiert (ohne unique_coordinates_global)
7. SurfSpotSessionStats: user Feld + per-User unique_together

---

## Verification

- Existierende Spots bleiben private, funktionieren wie bisher ✓
- Admin kann Spot auf "public" setzen via Django Admin ✓
- Anderer User sieht public spots in spot_list/spot_map ✓
- User kann Session an public spot erstellen + CSV upload ✓
- User kann Preferences inline auf Insights-Tab editieren (HTMX) ✓
- AnglePicker mit Leaflet Legend zeigt Swell/Wind Richtungen auf insightsMap ✓
- Edit-Modus: AnglePicker wechselt zu editable, Werte synced zu Inputs ✓
- "Auto-suggest from Sessions" berechnet P10-P90 Vorschlaege (>=5 Sessions) ✓
- "Set Your Optimal Conditions" CTA fuer Spots ohne Preferences (<5 Sessions) ✓
- SessionStats pro User aggregiert ✓
- Private spots haben Lock-Icon ✓
- `pytest .` — 208 Tests bestanden ✓

## Nicht in Scope (spaetere Features)

- Pending/Request-Flow fuer public spots
- Spot-Duplikat-Erkennung beim Erstellen ("Meinst du Zurriola?")
- Coordinate-Deduplication fuer Weather API calls
- Globale Community-Stats (aggregiert ueber alle User)
- Mobile-Optimierung AnglePicker
- Bidirektionaler Sync: Manuelle Eingabe in Direction-Inputs → AnglePicker-Update (aktuell nur map → inputs)
