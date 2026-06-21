# Mealie API — Referenz für den Speiseplan-Skill

Recherchiert & verifiziert am 2026-06-13 gegen eine Mealie-Instanz.

## Instanz

- **Base URL:** kommt aus `mealie.json` (z. B. `https://mealie.example.com`; hier meist hinter einem Reverse-Proxy, intern oft auch per LAN-IP erreichbar)
- **Version:** getestet gegen den `develop`-Channel, `enableOpenai: true`
- **Auth:** Long-Lived API-Token (Bearer). Liegt in `mealie.json` (Skill-Verzeichnis).
  Erstellt in Mealie unter *Einstellungen → API-Tokens*.
- **User:** ein Admin-User; Gruppe und Haushalt z. B. `home` / `family` (Beispielwerte, je nach Setup).

Alle Requests:
```
Authorization: Bearer <token>
Content-Type: application/json   (bei POST/PUT/PATCH)
```

## Verifizierte Endpunkte

| Zweck | Methode & Pfad | Ergebnis |
|------|----------------|----------|
| Token prüfen | `GET /api/users/self` | 200, User-Objekt |
| Server-Info | `GET /api/app/about` | 200, ohne Auth |
| Pool auflisten | `GET /api/recipes?page=1&perPage=100` | 200, paginiert (`items`, `total`, `total_pages`) |
| Rezept-Details | `GET /api/recipes/{slug}` | 200, volles Objekt inkl. `recipeIngredient`, `recipeInstructions` |
| Rezept anlegen | `POST /api/recipes` mit `{"name":"..."}` | 201, gibt **slug** als String zurück |
| Rezept ändern | `PUT /api/recipes/{slug}` mit **vollem** Objekt | 200 |
| Rezept löschen | `DELETE /api/recipes/{slug}` | 200 |
| Tags | `GET/POST /api/organizers/tags`, `DELETE /api/organizers/tags/{id}` | 200/201 |
| Kategorien | `GET/POST /api/organizers/categories`, `DELETE .../{id}` | 200/201 |
| Import per URL | `POST /api/recipes/create/url` mit `{"url":"..."}` | scrapt Rezept (Alternative, wenn Quelle existiert) |

Aktueller Pool-Stand bei Recherche: **17 Rezepte**. Tags leer; Kategorien:
`Salat`, `Low and slow`, `Mittagessen`, `Midweek meal`.

## ⚠️ Wichtigste Erkenntnis: Anlegen NUR per voller PUT

Ein **partielles `PATCH`** mit nackten Zutaten-Strings (`{"recipeIngredient":[{"originalText":"200 g Spaghetti"}]}`)
schlägt mit **HTTP 500** fehl. Robuster, verifizierter Weg:

1. `POST /api/recipes` `{"name": "..."}` → slug
2. `GET /api/recipes/{slug}` → volles Rezept-Objekt holen
3. Felder im Objekt setzen (siehe Zutaten-/Schritt-Shape unten)
4. `PUT /api/recipes/{slug}` mit dem **kompletten** Objekt → 200

Genau das kapselt `mealie_api.py add`.

### Shape: Zutat (`recipeIngredient[]`)
```json
{ "quantity": null, "unit": null, "food": null, "referencedRecipe": null,
  "note": "200 g Spaghetti", "display": "200 g Spaghetti", "title": "",
  "originalText": "200 g Spaghetti", "referenceId": "<uuid4>" }
```
Freitext (`note`/`display`/`originalText` gleich setzen) genügt; eine Verknüpfung mit
der Food-/Unit-Datenbank ist optional und hier nicht nötig.

### Shape: Schritt (`recipeInstructions[]`)
```json
{ "id": "<uuid4>", "title": "", "summary": "", "text": "Nudeln kochen.", "ingredientReferences": [] }
```

### Tags/Kategorien zuweisen
Müssen als volle Objekte (`id`, `name`, `slug`) im Rezept stehen. Nicht vorhandene
zuerst per `POST /api/organizers/{tags|categories}` `{"name":"..."}` anlegen, dann das
zurückgegebene Objekt in `tags` bzw. `recipeCategory` eintragen. `mealie_api.py`
erledigt „lookup-or-create" automatisch.

## Tag-Konvention (Workflow)

- **`aktuell`** — Rezepte der laufenden Woche (kurzfristige Ablage). Werden durch
  `clear-week` aufgeräumt oder durch `promote` zu Favoriten gemacht.
- **`Speiseplan`** — dauerhafte Favoriten (der „Pool", aus dem gemischt wird).

`mealie_api.py list` blendet `aktuell` standardmäßig aus, damit der Favoriten-Pool
sauber bleibt.

## Einkaufslisten, Labels, Mealplan

**Pfad-Versionierung — live verifiziert 2026-06-20** gegen diese Instanz:
- Shopping-Listen/-Items: **`/api/households/...`** (groups → 404)
- Mealplans: **`/api/households/...`** (groups → 404)
- Labels: **`/api/groups/labels`** (households → 404)

`mealie_api.py` probt diese Prefixe zur Laufzeit selbst, funktioniert also auch nach
einem Versions-Upgrade weiter.

| Zweck | Methode & Pfad (verifiziert) |
|------|------------------------------|
| Listen auflisten | `GET /api/households/shopping/lists` (paginiert) |
| Liste anlegen | `POST /api/households/shopping/lists` `{"name":"Wocheneinkauf"}` |
| Liste inkl. Items | `GET /api/households/shopping/lists/{id}` → Feld `listItems` |
| Item anlegen (bulk) | `POST /api/households/shopping/items/create-bulk` mit Array |
| Item anlegen (einzeln) | `POST /api/households/shopping/items` |
| Item löschen | `DELETE /api/households/shopping/items/{id}` |
| Labels | `GET/POST /api/groups/labels` `{"name":"Aldi"}` → `{id,name,color}` |
| Mealplan auflisten (Bereich) | `GET /api/households/mealplans?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD&perPage=200` → Feld `items` |
| Mealplan-Eintrag | `POST /api/households/mealplans` `{date,entryType,recipeId\|title,text}` |
| Mealplan löschen | `DELETE /api/households/mealplans/{id}` |

Hinweis: Wird ein Rezept gelöscht, entfernt Mealie zugehörige Mealplan-Einträge
automatisch (kaskadierend). Labels `Aldi` und `Rewe-Edeka` sind bereits angelegt.

**Mealplan-Konvention (Workflow):** Pro Tag werden `lunch` und `dinner` getrennt
eingetragen (`entryType`: `breakfast|lunch|dinner|side`). Abendessen = das gekochte
Rezept (`recipeId`/`recipe`). Mittagessen **hybrid**: Reste vom Vortag verlinken einfach
das Rezept des Vortagsgerichts; ein frischer Salat ohne eigenes Rezept wird als Notiz
(`title`/`text`) gesetzt. `mealie_api.py mealplan-set` baut den Kalender per **Replace**
(Default) im Datumsbereich der Eingabe neu auf — es löscht vorhandene Einträge in
`[min(date)..max(date)]` (GET-Bereich oben → `DELETE`) und legt dann neu an. So bleibt der
Schritt idempotent; `replace:false` hängt nur an.

**Shape: Shopping-Item** (Freitext-Artikel mit Shop-Label):
```json
{ "shoppingListId": "<id>", "note": "400 g De-Cecco-Penne",
  "quantity": 0, "isFood": false, "checked": false, "labelId": "<label-id>" }
```
**Wichtig (verifiziert 2026-06-20):** `quantity` MUSS `0` sein. Bei `1` (oder
weggelassen → Default 1) rendert Mealie `display` als „1 400 g De-Cecco-Penne" — eine
störende „1" vor dem Text. Mit `0` ist `display` sauber. Freitext steht in `note`;
`isFood:false` = reiner Notiz-Artikel.

## Helfer-Skript `mealie_api.py`

Liest Config aus `mealie.json` im selben Verzeichnis. Nur Python-Standardbibliothek
(`urllib`), keine externen Pakete nötig. Alle Inhalte kommen als **JSON über stdin** —
das Modell formuliert einmal, das Skript erledigt die API-Calls.

| Befehl | Eingabe (stdin) | Wirkung |
|--------|-----------------|---------|
| `list [--tag N] [--exclude-tag N]` | — | Pool-Übersicht; Standard ohne `aktuell` |
| `add` | ein Rezept-JSON | legt EIN Rezept an (POST→GET→PUT) |
| `week-recipes-set` | `{"recipes":[…]}` | legt Wochen-Rezepte an, alle Tag `aktuell` |
| `promote` | `{"names":[…]}` / `{"slugs":[…]}` | Tag `aktuell` → `Speiseplan` |
| `clear-week` | — | löscht alle `aktuell`-Rezepte |
| `shopping-set` | `{"list","mode","items":[{name,label}]}` | (re)befüllt Einkaufsliste mit Labels |
| `mealplan-set` | `{"replace":true,"entries":[{date,entryType,recipe\|title,text}]}` | füllt den Wochen-Kalender (Mittag/Abend); Replace im Datumsbereich (idempotent) |

Genaue Feldlisten stehen im Docstring-Header von `mealie_api.py`.

## Beobachtungen / mögliche Aufräum-Aufgaben (nicht dringend)

- Mehrere Pool-Rezepte tragen KI-Artefakte im Namen, z. B. „… mindestens -20 % Kalorien
  im Vergleich zu den anderen Rezepten". Bei Gelegenheit umbenennen.
- Die meisten Rezepte haben `lastMade: nie` — `lastMade`/`rating` könnten künftig zur
  Rotations-/Favoritenlogik genutzt werden (derzeit übernimmt das `history.md`).
