# Fix Step 3: Timezone Migration (Rewrite)

## Was beim ersten Versuch schief ging

Die alte Migration prueft Row-fuer-Row gegen die DB ob der Ziel-Timestamp schon existiert.
Problem: Row T14:00 will zu T13:00 shiften, findet die noch-nicht-verschobene Row T13:00,
denkt "Kollision", loescht sich. Kaskadeneffekt: fast alle 245K Rows geloescht statt verschoben.

## Datenbestand (verifiziert)

- **OpenMeteo:** 328,008 Rows, Sep 2025 - Maerz 2026 (NUR diese Source betroffen)
- **StormGlass:** 8,318 Rows, Sep 2023 - Maerz 2026 (korrekt, nutzt UTC mit "Z")
- 95 Spots in 6 Zeitzonen

| Zeitzone | Spots | Sommer-Offset | Winter-Offset | DST? |
|----------|-------|---------------|---------------|------|
| Europe/Madrid | 54 | -2h (CEST) | -1h (CET) | Ja, 26.Okt 2025 |
| Europe/Lisbon | 28 | -1h (WEST) | 0h (WET) | Ja, 26.Okt 2025 |
| Europe/Paris | 9 | -2h (CEST) | -1h (CET) | Ja, 26.Okt 2025 |
| Europe/Berlin | 1 | -2h (CEST) | -1h (CET) | Ja, 26.Okt 2025 |
| Africa/Windhoek | 1 | -2h | -2h | Nein |
| America/Managua | 2 | +6h | +6h | Nein |

Der Herbst-DST-Wechsel (26. Oktober 2025) liegt IM Datenbereich.
Der Fruehlings-DST-Wechsel (29. Maerz 2026) liegt NICHT im aktuellen Datenbereich,
muss aber trotzdem korrekt gehandhabt werden (Robustheit).

## DST Edge Cases (gruendlich analysiert)

### Herbst-Transition (26. Okt, Uhren zurueck, z.B. Madrid)

Stored (lokal) → Ziel (UTC):
```
T00:00 (CEST, -2h) → 25.Okt 22:00    Offset wechselt bei T03:00:
T01:00 (CEST, -2h) → 25.Okt 23:00    CEST T02:00 → 26.Okt 00:00
T02:00 (CEST, -2h) → 26.Okt 00:00    CET  T03:00 → 26.Okt 02:00
T03:00 (CET,  -1h) → 26.Okt 02:00    → LUECKE bei 01:00 UTC, KEINE Kollision
T04:00 (CET,  -1h) → 26.Okt 03:00
...
```

**Ergebnis:** Keine Kollision. Luecke bei UTC 01:00 (akzeptabel — die Stunde existiert
in den Originaldaten nicht, weil die API 24 kontinuierliche Lokalstunden liefert).

### Fruehlings-Transition (29. Maerz, Uhren vor, z.B. Madrid)

Stored (lokal) → Ziel (UTC):
```
T00:00 (CET,  -1h) → 28.Maerz 23:00
T01:00 (CET,  -1h) → 29.Maerz 00:00
T02:00 (CET,  -1h) → 29.Maerz 01:00    ← Python fold=0: CET Offset
T03:00 (CEST, -2h) → 29.Maerz 01:00    ← KOLLISION mit T02:00!
T04:00 (CEST, -2h) → 29.Maerz 02:00
...
```

**Ergebnis:** EINE Kollision pro Spot (T02:00 und T03:00 mappen beide auf UTC 01:00).
Aktuell NICHT im Dataset (neueste Daten: 12. Maerz 2026), aber der Code muss es handlen.

**Warum `fold=0` bei T02:00:** `datetime.replace(tzinfo=tz)` setzt `fold=0` (Default).
Am Fruehjahrs-DST-Gap (02:00 existiert nicht lokal) interpretiert Python `fold=0` als CET
(Offset +1h), nicht CEST (+2h). Dadurch: T02:00 → UTC 01:00 (statt UTC 00:00).

### Tagesgrenzen

Rows koennen beim Shift ueber Tagesgrenzen wandern (z.B. T00:00 → T22:00 Vortag).
Kein Problem: PostgreSQL `datetime - INTERVAL 'Xh'` handhabt das korrekt.
Innerhalb eines UPDATE-Statements: alle Rows shiften gleichzeitig, Unique Constraint
wird erst NACH dem Statement geprueft. Alte Row an T22:00 ist dann schon woanders.

## Schritt 0: Wetterdaten-Snapshot VOR Migration

Bevor irgendetwas verschoben wird: alle Wetterdaten an Session-Tagen als CSV
in `data/weather-data/` speichern. Damit koennen wir nach der Migration vergleichen.

**Scope:** 72 Spots mit Sessions, 277 Spot+Tag-Kombinationen, ~6,510 Weather Rows.

**Implementierung:** Management Command oder einmaliges Script im Docker-Container:

```python
# Fuer jeden Spot mit Sessions:
#   Fuer jeden Session-Tag:
#     Alle WeatherData Rows (alle Sources) an diesem Tag laden
#     In DataFrame sammeln
# DataFrame als CSV speichern: data/weather-data/pre_migration_snapshot.csv
```

Spalten: `spot_id, spot_name, source, datetime, wave_height, swell_wave_height,
swell_wave_direction, swell_wave_period, wind_speed, wind_direction, air_temperature, ...`

**Verifikation nach Migration:**
- Gleichen Export nochmal machen → `post_migration_snapshot.csv`
- Vergleichen: Timestamps sollten um den Offset verschoben sein, Werte identisch
- Spot mit Sessions in Lissabon (WET=UTC+0 im Winter): keine Aenderung erwartet
- Spot mit Sessions in Madrid (CET=UTC+1 im Winter): alle Winter-Timestamps -1h

## Algorithmus

### Phase 1: Analyse (Dry-Run)

Fuer jeden Spot mit OpenMeteo-Daten:

```
1. Timezone bestimmen (timezonefinder aus Koordinaten)
2. ALLE Row-IDs + Timestamps laden
3. Fuer jede Row: Ziel-UTC berechnen via zoneinfo
4. Nach Offset gruppieren: offset_seconds → [row_ids]
5. Kollisions-Check: Gibt es 2 Source-Rows mit demselben Ziel-Timestamp?
6. Bericht ausgeben:
   - Pro Offset-Gruppe: Anzahl Rows, Zeitraum, Shift-Richtung
   - Kollisionen: welche Rows betroffen, was passiert mit ihnen
```

### Phase 2: Shift (--apply)

Fuer jeden Spot, sequentiell:

```
1. Row-Count VOR dem Shift merken
2. Kollisionen behandeln:
   - Fuer jedes Kollisionspaar: eine Row loeschen (die mit dem kleineren Offset,
     also die "fruehere" Lokalzeit, da beide denselben Wert repraesentieren)
   - Klar loggen welche Row geloescht wird und warum
3. Offset-Gruppen nach absolutem Offset sortiert verarbeiten (groesster zuerst):
   - Ein SQL UPDATE pro Gruppe: UPDATE ... SET datetime = datetime - INTERVAL 'Xs' WHERE id = ANY(...)
   - Alle Rows der Gruppe shiften atomar → kein Kollisionsrisiko innerhalb der Gruppe
4. Row-Count NACH dem Shift pruefen
   - Erwartung: vorher - Anzahl_Kollisionen == nachher
   - Bei Abweichung: ROLLBACK + Fehlermeldung
```

### Warum "groesster Offset zuerst"

Beispiel Madrid am 26. Oktober (Herbst-DST):
- Gruppe -2h (CEST, Sep-Okt): Rows bewegen sich 2h zurueck (weiter weg)
- Gruppe -1h (CET, Okt-Maerz): Rows bewegen sich 1h zurueck (in den freigewordenen Raum)

Wenn -2h zuerst: CEST T02:00 → T00:00, dann CET T03:00 → T02:00. Kein Konflikt.
Wenn -1h zuerst: CET T03:00 → T02:00, wo noch die unverschobene CEST T02:00 steht.
→ Unique Constraint Violation!

Fuer negative Offsets (z.B. Managua +6h = Rows muessen 6h VORWAERTS): Diese verschieben
sich in die andere Richtung. Hier muss der kleinste (negativste) Offset zuerst.

**Generische Regel:** Offsets absteigend sortieren (groesster positiver zuerst).
Dadurch bewegen sich die Rows mit dem groessten Shift zuerst "aus dem Weg".

## Sicherheitsmassnahmen

1. **Backup vor Ausfuehrung** (bereits gemacht, muss vor --apply aktuell sein)
2. **Dry-Run** (Default): zeigt exakt was passieren wird, pro Spot, pro Offset-Gruppe
3. **`--apply --spot <name>`**: Erstmal an EINEM Spot testen, Output verifizieren
4. **Row-Count-Verifikation**: vorher vs. nachher, Abbruch bei Abweichung
5. **`transaction.atomic()`**: alles pro Spot in einer Transaktion, Rollback bei Fehler
6. **Kollisionen explizit loggen**: keine stille Loeschung

## Implementierung

**Datei:** `services/surfhub/weather/management/commands/fix_weather_timezone.py` (ueberschreiben)

**CLI:**
```
python manage.py fix_weather_timezone              # Dry-Run alle Spots
python manage.py fix_weather_timezone --apply --spot "Salinas y Espartal"  # Ein Spot
python manage.py fix_weather_timezone --apply      # Alle Spots
```

**Output Dry-Run:**
```
=== OpenMeteo Timezone Fix (DRY RUN) ===
Total OpenMeteo rows: 328,008

Spot: Salinas y Espartal (Europe/Madrid)
  Offset -2h: 2,832 rows (2025-09-05 to 2025-10-26)
  Offset -1h: 1,704 rows (2025-10-26 to 2026-03-12)
  Collisions: 0
  Total: 4,536 rows to shift

Spot: Praia da Cordoama (Europe/Lisbon)
  Offset -1h: 2,184 rows (2025-09-05 to 2025-10-26)
  Offset  0h: 2,184 rows (skip, already UTC)
  Collisions: 0
  Total: 2,184 rows to shift
...
Summary: 328,008 rows analyzed, ~X rows to shift, 0 collisions
```

**Output Apply:**
```
=== OpenMeteo Timezone Fix (APPLYING) ===

Spot: Salinas y Espartal (Europe/Madrid)
  Shifting -2h group: 2,832 rows... OK
  Shifting -1h group: 1,704 rows... OK
  Verification: 4,536 before, 4,536 after ✓

...
Done: X rows shifted, 0 collisions deleted
```

## Verifikation nach dem Shift

1. **Row-Count:** muss unveraendert sein (ausser Kollisionen, max 1 pro Spot bei Fruehlings-DST)
2. **Stichprobe:** Fuer 2-3 Spots: einen Timestamp aus DB lesen, mit OpenMeteo API
   `timezone=UTC` vergleichen. Swell-Werte muessen uebereinstimmen.
3. **Luecken-Check:** Am Herbst-DST-Tag (26.Okt) eine 1h-Luecke bei UTC 01:00 ist erwartbar.
