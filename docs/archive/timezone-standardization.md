# Timezone-Standardisierung: True UTC in DB + Spot-Lokalzeit im Display

## Kontext

Drei Datenquellen haben unterschiedliche Timezone-Behandlung:
- **OpenMeteo** (328K rows): Lokal-als-UTC gespeichert → bereits lokal zu true UTC gefixt via `fix_weather_timezone.py`
- **StormGlass** (8K rows): Bereits korrekt UTC
- **Garmin Sessions** (~200 rows): Lokal-als-UTC gespeichert → **muss noch gefixt werden**

Garmin exportiert Lokalzeit (verifiziert: Guethary Sunset Session 19:37 CSV = 19:37 Ortszeit CEST).
Parser nutzt `timezone.make_aware(dt)` was UTC annimmt → Session in Madrid um 17:00 CEST wird als 17:00 UTC statt 15:00 UTC gespeichert.

**Ziel**: Alle Daten in true UTC in der DB. Darstellung in Spot-Lokalzeit.

## Bereits erledigt (lokale Dev-DB)

- OpenMeteo weather timestamps zu true UTC migriert (`fix_weather_timezone.py`)
- OpenMeteo API auf `timezone="UTC"` umgestellt (`weather/services.py`)
- StormGlass gap detection auf `count() >= 12` gefixt (`weather/tasks.py`)
- Historical fetch skip logic gefixt: `.exists()` → `count() >= 12` (`weather/tasks.py`)
- Tests aktualisiert

**Noch nicht auf Production deployed.**

---

## Implementierung in 4 Schritten

### Schritt 1: Helper-Funktion `get_spot_timezone()`

**Datei**: `services/surfhub/surf/utils.py`

TimezoneFinder ist eine Python-Bibliothek mit eingebetteten Shapefile-Daten (~40MB RAM).
Kein Netzwerk, kein Hintergrund-Prozess. Funktionsaufruf → sofortiges Ergebnis.
Lazy Singleton: Erstes `timezone_at()` erstellt das Objekt (~0.5s), danach sofort.

```python
_tf = None

def get_spot_timezone(spot):
    """ZoneInfo fuer Spot aus Koordinaten. Fallback: UTC."""
    global _tf
    if not (spot.latitude and spot.longitude):
        return ZoneInfo("UTC")
    if _tf is None:
        _tf = TimezoneFinder()
    tz_name = _tf.timezone_at(lat=float(spot.latitude), lng=float(spot.longitude))
    return ZoneInfo(tz_name) if tz_name else ZoneInfo("UTC")
```

Wird in allen folgenden Schritten wiederverwendet.

### Schritt 2: Session-Timestamps zu true UTC migrieren

**Neue Datei**: `services/surfhub/surf/management/commands/fix_session_timezone.py`

Gleicher Ansatz wie `fix_weather_timezone.py`:
1. Fuer jeden Spot: Timezone aus Koordinaten bestimmen
2. Fuer jede Session: stored datetime als Lokalzeit interpretieren, Offset berechnen
3. Nach Offset gruppieren, pro Gruppe ein SQL UPDATE
4. Dry-run default, `--apply` zum Ausfuehren

Unterschiede zu Weather-Fix:
- ~200 Sessions statt 328K Weather rows
- `unique_together = ["surfspot", "datetime", "user"]` — Kollisionen extrem unwahrscheinlich
  (Sessions Minuten auseinander, Shift nur 1-2h)
- Trotzdem Kollisions-Check einbauen fuer Robustheit

**CLI:**
```
python manage.py fix_session_timezone                          # dry-run
python manage.py fix_session_timezone --apply --spot "Salinas" # ein Spot
python manage.py fix_session_timezone --apply                  # alle
```

### Schritt 3: CSV-Import + manuelle Eingabe fixen (going forward)

**3a) Garmin CSV Parser** (`services/surfhub/surf/utils.py`)

`_parse_datetime()` aendern: statt `timezone.make_aware(dt)` (nimmt UTC an):
```python
# Interpretiere naive Garmin-Zeit als Spot-Lokalzeit, konvertiere zu UTC
local_dt = dt.replace(tzinfo=self.spot_timezone)
return local_dt.astimezone(ZoneInfo("UTC"))
```

`GarminCSVParser.__init__()`: neuer Parameter `spot_timezone: ZoneInfo`
`process_garmin_csv_upload_for_spot()`: Spot-Timezone ableiten und an Parser uebergeben.

**3b) Manuelle Session-Erstellung** (`services/surfhub/surf/views.py`)

`session_create` View: Nach `form.is_valid()`, eingegebene Zeit als Spot-Lokalzeit interpretieren:
```python
spot_tz = get_spot_timezone(spot)
naive_dt = session.datetime.replace(tzinfo=None)
local_dt = naive_dt.replace(tzinfo=spot_tz)
session.datetime = local_dt.astimezone(ZoneInfo("UTC"))
```

`session_edit` View: Gleiche Konvertierung bei POST.
Bei GET: stored UTC zurueck zu Spot-Lokal fuer Form-Prefill.

### Schritt 4: Darstellung in Spot-Lokalzeit

**Ansatz**: Django's `{% load tz %}` + `{% timezone spot_tz %}` Template-Tags.
Alle `|date` Filter innerhalb des Blocks nutzen automatisch die angegebene Timezone.

**Views** — Spot-Timezone in Context mitgeben:

| View | Datei | Aenderung |
|------|-------|-----------|
| `spot_detail` | `surf/views.py:153` | `spot_tz = get_spot_timezone(spot)` in Context |
| `session_detail` | `surf/views.py:303` | `spot_tz = get_spot_timezone(session.surfspot)` in Context |

**Templates** — Zeiten in Spot-Timezone wrappen:

| Template | Was | Wie |
|----------|-----|-----|
| `spot_detail.html` | Forecast-Stunden, Nowcast, Sunrise/Sunset | `{% timezone spot_tz %}...{% endtimezone %}` |
| `session_detail.html` | Session-Zeit, Weather-Timeline | `{% timezone spot_tz %}...{% endtimezone %}` |

`sun.py` gibt UTC zurueck (verifiziert) → `{% timezone %}` konvertiert korrekt zu Spot-Lokal.

**Session-Liste**: Custom Template-Filter fuer gemischte Spots:
```python
# surf/templatetags/surf_tz.py
@register.filter
def in_spot_tz(dt, spot):
    tz = get_spot_timezone(spot)
    return dt.astimezone(tz)
```
Usage: `{{ session.datetime|in_spot_tz:session.surfspot|date:"M d, Y g:i A" }}`

**JS-Pattern entfernen**: `data-utc-time` + `toLocaleTimeString()` in `spot_detail.html`
durch Server-seitige Timezone-Konvertierung ersetzen.

**Timezone-Label**: Neben Zeitangaben die Abkuerzung anzeigen, z.B. "17:26 CET".
Django: `|date:"e"` gibt Timezone-Abkuerzung.

---

## Dateien (Zusammenfassung)

| Datei | Aenderung |
|-------|-----------|
| `surf/utils.py` | `get_spot_timezone()` Helper + CSV Parser Fix |
| `surf/management/commands/fix_session_timezone.py` | Neu: Migration Command |
| `surf/views.py` | session_create/edit UTC-Konvertierung + Context fuer Templates |
| `surf/forms.py` | Help-Text fuer datetime-Feld ("Ortszeit am Spot") |
| `surf/templatetags/surf_tz.py` | Neu: `in_spot_tz` Filter |
| `surf/templates/surf/spot_detail.html` | `{% timezone %}` Wrapping |
| `surf/templates/surf/session_detail.html` | `{% timezone %}` Wrapping |
| `weather/tasks.py` | Bereits gefixt (fetch skip logic) |

## Ausfuehrungsreihenfolge

**Lokal testen:**
1. Alle Code-Aenderungen implementieren (Schritte 1-4)
2. Lokal testen mit Dev-DB (Backup bereit)
3. Naechste Surf-Session in Spanien (CET=UTC+1) als Live-Test

**Production-Deployment:**

```bash
# 1. Deploy code (includes all timezone fixes + display changes)
#    Tag and push, or manual deploy via CI/CD

# 2. DB backup
docker compose exec db-postgres pg_dump -U surfhub surfhub > backup_pre_tz_$(date +%Y%m%d_%H%M%S).sql

# 3. Fix OpenMeteo weather timestamps (328K rows, ~2min)
docker compose exec surfhub uv run python manage.py fix_weather_timezone 2>&1 | tee fix_weather_tz_dryrun_$(date +%Y%m%d_%H%M%S).log
# Review dry-run output, then:
docker compose exec surfhub uv run python manage.py fix_weather_timezone --apply 2>&1 | tee fix_weather_tz_apply_$(date +%Y%m%d_%H%M%S).log

# 4. Fix session timestamps (~200 rows)
docker compose exec surfhub uv run python manage.py fix_session_timezone 2>&1 | tee fix_session_tz_dryrun_$(date +%Y%m%d_%H%M%S).log
# Review dry-run output, then:
docker compose exec surfhub uv run python manage.py fix_session_timezone --apply 2>&1 | tee fix_session_tz_apply_$(date +%Y%m%d_%H%M%S).log

# 5. Verification: spot-check known sessions in the UI
#    - Session times should match photos/memory
#    - Hourly weather timeline should align with session time
#    - Forecast hours on spot detail should show spot-local time
```

## Verifikation

- Dry-run beider Migration-Commands vor --apply
- Row-Count vorher/nachher identisch
- Stichproben: Session-Zeiten muessen mit Erinnerung/Fotos uebereinstimmen
- Forecast-Stunden in spot_detail muessen Spot-Lokalzeit zeigen
- Tests: Parser-Test mit CEST-Spot, View-Test fuer UTC-Konvertierung, Filter-Test

## Schritt 5: Dokumentation aktualisieren ✓

- **`docs/SPEC.md`**: Section 6 "Timezone Handling" added (storage, detection, display rules, ingestion, migration history)
- **`docs/DECISIONS.md`**: ADR-014 "True UTC storage with spot-local display" added
- **`CLAUDE.md`**: "Timezone Convention" section added to Development Notes

## Offene Fragen

1. **Forecast-Query Tagesgrenze**: `spot_detail` nutzt UTC-Mitternacht als Startpunkt.
   Soll das auf Spot-Lokal-Mitternacht geaendert werden? Vorschlag: spaeter, kein Blocker.
