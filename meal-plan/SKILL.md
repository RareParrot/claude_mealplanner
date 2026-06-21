---
name: meal-plan
description: Erstelle einen Speiseplan für einen definierten Zeitraum mit Einkaufsliste und detaillierten Rezepten. Berücksichtigt Saisonalität und sorgt über Wochen hinweg für Abwechslung durch eine Meal-History.
---

# Speiseplan-Skill

Hilft dem Nutzer, einen Wochen-/Mehrtages-Speiseplan zu erstellen. Immer auf Deutsch antworten.

## Ablauf

### 0. Favoriten aufnehmen — NACH dem Kochen (wenn der Nutzer welche nennt)

Favoriten werden **nachträglich** aufgenommen: Wenn der Nutzer ein Gericht der **letzten Woche** lobt („das X war super, nimm es auf"), muss das vollständige Rezept **nicht** rekonstruiert werden — es liegt bereits in Mealie mit Tag `aktuell` (siehe Step 6). Mach es so:

1. Zeige die Wochen-Rezepte: `python ~/.claude/skills/meal-plan/mealie_api.py list --tag aktuell`.
2. Promote die genannten Gerichte (Tag `aktuell` → `Speiseplan`):
   ```
   echo '{"names":["Gericht A","Gericht B"]}' | python ~/.claude/skills/meal-plan/mealie_api.py promote
   ```
   Damit bleiben sie dauerhaft als Favoriten im Pool; nicht promotete `aktuell`-Rezepte werden beim nächsten Plan automatisch aufgeräumt (Step 1).

### 1. History lesen + Mealie-Pool laden + Woche aufräumen (zuerst!)

1. Lies `history.md` im Skill-Verzeichnis (`~/.claude/skills/meal-plan/history.md`). Merke dir die Gerichte und Hauptzutaten der letzten ~4 Wochen, um sie im neuen Plan zu vermeiden und für Küchen-Abwechslung zu sorgen.
2. Lade den **Favoriten-Pool**: `python ~/.claude/skills/meal-plan/mealie_api.py list`. Das blendet `aktuell`-Rezepte automatisch aus → du siehst nur die echten Favoriten, aus denen du mischst.
3. **Wenn der Nutzer keine Favoriten mehr promoten will:** räume die alten Wochen-Rezepte auf: `python ~/.claude/skills/meal-plan/mealie_api.py clear-week`. (Erst NACH Step 0, damit nichts verloren geht, das noch promotet werden soll.)

### 2. Kontext einholen

Stelle exakt **diese zwei Fragen** mit AskUserQuestion (keine weiteren Fragen):

1. **Zeitraum:** "Von wann bis wann soll der Plan gehen?"
2. **Besonderheiten:** "Gibt es Tage mit Besonderheiten (kein Essen, mehr Gäste, Einladungen, Events)?"

**Explizit NICHT fragen nach:**
- Allergenen, Unverträglichkeiten, Ernährungseinschränkungen
- Küchen-/Geschmackspräferenzen → Default: bunte Mischung über verschiedene Länderküchen
- Zeitbudget → Default: 30–45 Min Wochentage, aufwändiger am Wochenende
- Wanderungen/Lunchpakete (außer der Nutzer erwähnt das explizit in "Besonderheiten")

### 3. Rahmenbedingungen (stehen fest)

- **2 Personen**, aber **4 Portionen** kochen, wenn am Folgetag Reste-Mittagessen sinnvoll ist
- **Dienstag = Takeaway-Tag** → immer ohne Abendessen-Planung, **außer** der Nutzer erwähnt unter "Besonderheiten" ausdrücklich, dass Di gekocht wird
- Mittagessen = Reste vom Vortag oder frische Salate/Bowls (wenn keine Reste verfügbar sind → frischen Salat einplanen und dessen Zutaten in Einkaufsliste)
- Frühstück wird **nicht** geplant
- Wochenende: gerne aufwändiger; Wochentage: schnell (30–45 Min), gesund
- **Überwiegend vegetarisch**, 1–2 Fleisch-/Fischgerichte pro Woche OK
- **Einkauf nur einmal** am Planungsstart → Fisch/Fleisch früh in der Woche einplanen (max. 2–3 Tage Kühlschrank); empfindliches Gemüse früh, robustes später
- Gut ausgestattete Küche, erfahrene Köche → auch anspruchsvollere Techniken OK
- **Saisonalität beachten:** Heutiges Datum prüfen und saisonale Zutaten nutzen (z.B. April: Spargel, Bärlauch, Radieschen; Oktober: Kürbis, Pilze, Kohl; usw.)

### 4. Plan entwerfen — Mix aus bekannt + neu

- **Mische bekannte Rezepte aus dem Mealie-Pool mit neuen Gerichten — aktuell mit klarem Übergewicht auf NEU.** Nimm pro Woche nur **1–2 bekannte Favoriten** aus dem Pool dazu, der Rest sind neue Gerichte. Hintergrund: Der Pool ist noch klein. Wenn er über die Zeit wächst und besser zu Saison/Abwechslung passt, darf der bekannte Anteil steigen.
- Wähle bekannte Rezepte nur, wenn sie passen: **Saison**, **Länderküchen-Abwechslung** und **nicht** in den letzten 3–4 Wochen laut `history.md` gekocht.
- Vermeide Gerichte und Haupt-Proteine/Hauptzutaten, die laut `history.md` in den letzten 3–4 Wochen schon auf dem Tisch waren
- Variiere Länderküchen bewusst (italienisch, asiatisch, indisch, orientalisch, deutsch/regional-saisonal, mexikanisch, französisch, japanisch, …)
- Achte auf Resteverwertungs-Logik (was wärmt gut auf? was nicht?)
- Für **bekannte** Rezepte: nutze die in Mealie gespeicherten Details (`GET /api/recipes/{slug}`) als Basis. **Überarbeite sie still, wenn sie schwach sind** — lückenhafte/fehlende Schritte, fehlende Mengen, oder KI-Artefakte im Namen (z. B. „… mindestens -20 % Kalorien …") — bevor du sie präsentierst. Präsentiere immer ein vollständiges, sauberes Rezept.

### 5. Plan vorstellen

Präsentiere den Entwurf kompakt und strukturiert:
- Pro Tag: Gericht + kurze Beschreibung + Zeitangabe + Portionenzahl
- Markiere die **Herkunft** je Gericht: 🟢 = bekannt aus Mealie, ✨ = neu
- Hinweise zur Resteverwertung
- Einkaufs-Timing-Hinweise (besonders für Fisch/Fleisch und empfindliches Gemüse)

Dann fragen: "Bist du mit der Auswahl zufrieden oder sollen wir etwas ändern?"

### 6. Nach Bestätigung: alles nach Mealie schreiben (statt in den Chat)

Ziel: Rezepte und Einkaufsliste leben in **Mealie** — die Frau sieht beides in der Mealie-Web-App, kein WhatsApp-Copy-Paste mehr. Das Modell erzeugt die Inhalte **einmal als JSON** und übergibt sie an `mealie_api.py`. Der Chat bekommt danach nur eine **kompakte Zusammenfassung + Mealie-Link**, nicht die vollen Rezepte.

**6a. Rezepte der Woche anlegen** (Tag `aktuell`):
```
echo '{"recipes":[
  {"name":"...","description":"...","recipeServings":4,
   "prepTime":"15 Minuten","performTime":"30 Minuten","totalTime":"45 Minuten",
   "ingredients":["Menge + Zutat", "..."],
   "instructions":["Schritt 1 ...","Schritt 2 ..."]},
  { ... }
]}' | python ~/.claude/skills/meal-plan/mealie_api.py week-recipes-set
```
Rezepte vollständig ausformulieren (konkrete Mengen, Temperaturen, Garzeiten — keine Platzhalter, keine bloßen Links). Bekannte Favoriten (🟢), die schon im Pool sind, **nicht** erneut anlegen. Die Tag-Zuordnung (welches Gericht an welchem Tag) wird **nicht** am Rezept gespeichert — sie wird erst in **6d** über das `date`-Feld in den Kalender geschrieben. (Merk dir die Tag→Gericht-Zuordnung aus deinem Plan für 6d.)

**6b. Vorrats-Check + Nicht-Lebensmittel abfragen** (genau hier, in **einer** AskUserQuestion-Runde mit zwei Fragen):

1. **Vorrats-Check (gegen `pantry.md`):** Lies `pantry.md` im Skill-Verzeichnis. Gleiche die Zutaten der Woche dagegen ab. Alles, was dort als Vorrat gelistet ist (Öle, Essige, Asia-/Würzsaucen wie **Sesamöl/Sojasauce/Mirin**, Grundgewürze, Honig, Senf, Mehl/Zucker, Brühe …), kommt **standardmäßig NICHT** auf die Einkaufsliste. Liste die in **dieser** Woche tatsächlich benötigten Vorrats-Artikel kurz als Multi-Select auf und frage: „Diese Sachen setze ich als Vorrat voraus — fehlt etwas davon (kommt dann mit auf die Liste)?" Nur die als fehlend markierten Artikel landen in 6c auf der Liste.
2. **Nicht-Lebensmittel:** „Sollen Drogerie-/Haushaltsartikel mit auf die Einkaufsliste (Toilettenpapier, Spülmittel, …)?" Antworten mit übernehmen.

Wenn der Nutzer sagt, ein Vorrat soll dauerhaft anders behandelt werden („X habe ich immer da" / „X bitte immer mitkaufen"), `pantry.md` entsprechend pflegen.

**6c. Einkaufsliste mit Shop-Labels anlegen.** Es kommen nur **frische/zu kaufende** Zutaten auf die Liste — **Vorräte aus `pantry.md` werden weggelassen**, außer der Nutzer hat sie in 6b als fehlend markiert. Teile **jeden** Artikel einem Shop zu und setze das passende `label`:
- **`Aldi`** — generisches Standard-Sortiment: Gemüse/Obst (Standard), Milchprodukte, Reis, Konserven, generische Vorräte, **generische Drogerie-/Haushaltsartikel**.
- **`Rewe-Edeka`** — Spezielles: frisches Fleisch/Fisch, Spezial-Gemüse das Aldi nicht führt, **De-Cecco-Pasta**, internationale/Asia-Zutaten, Gewürze, bestimmte Marken. **Im Zweifel (Lebensmittel) → `Rewe-Edeka`** (mehr Auswahl). Bei generischen Nicht-Lebensmitteln im Zweifel → `Aldi`.
```
echo '{"list":"Wocheneinkauf","mode":"replace","items":[
  {"name":"1 kg Karotten","label":"Aldi"},
  {"name":"400 g De-Cecco-Penne","label":"Rewe-Edeka"},
  {"name":"500 g Rinderhack (frisch)","label":"Rewe-Edeka"},
  {"name":"6 Rollen Toilettenpapier","label":"Aldi"}
]}' | python ~/.claude/skills/meal-plan/mealie_api.py shopping-set
```
`mode:"replace"` (Standard) baut die Liste jede Woche neu auf. Nur wenn der Nutzer möchte, dass von der Frau manuell ergänzte Artikel erhalten bleiben → `mode:"append"`.

**6d. Kalender füllen (Meal-Planner).** Verteile die Woche Tag-für-Tag in Mealies Meal-Planner, getrennt nach **Mittag (`lunch`)** und **Abend (`dinner`)**. So sieht die Frau direkt im Kalender, was wann ansteht.

Regeln:
- **Abendessen** = das gekochte Tagesgericht → `{"date","entryType":"dinner","recipe":"<Name>"}`. **Dienstag = Takeaway → kein Dinner** (außer der Nutzer hat unter „Besonderheiten" gesagt, dass Di gekocht wird). **Frühstück nie** eintragen.
- **Mittagessen (Hybrid):**
  - **Reste vom Vortag** → verlinke einfach das **Rezept des Vortagsgerichts**: `{"date","entryType":"lunch","recipe":"<Vortagsgericht>"}` (anklickbar im Kalender).
  - **Frischer Salat/Bowl ohne eigenes Rezept** → als Notiz: `{"date","entryType":"lunch","title":"Frischer Salat","text":"kurz, woraus"}`.
- Nutze die **exakten Rezeptnamen** aus 6a (bzw. die Pool-Namen der 🟢-Favoriten). `recipe` akzeptiert Name **oder** slug.

```
echo '{"replace":true,"entries":[
  {"date":"2026-06-22","entryType":"dinner","recipe":"Gericht A"},
  {"date":"2026-06-23","entryType":"lunch","recipe":"Gericht A"},
  {"date":"2026-06-23","entryType":"dinner","recipe":"Gericht B"},
  {"date":"2026-06-24","entryType":"lunch","title":"Frischer Salat","text":"Feldsalat, Radieschen, Sauerteig"}
]}' | python ~/.claude/skills/meal-plan/mealie_api.py mealplan-set
```
`replace:true` (Default) baut den Kalender im betroffenen Datumsbereich jede Woche neu auf (idempotent — erneuter Lauf dupliziert nicht). Nur wenn manuell ergänzte Kalender-Einträge erhalten bleiben sollen → `replace:false`.

**6e. Im Chat NUR kurz zusammenfassen:** pro Tag eine Zeile (Gericht + Herkunft 🟢/✨), Reste-/Timing-Hinweise, und die Mealie-Links (Rezepte-Pool gefiltert auf `aktuell`, Einkaufsliste, **Meal-Planner/Kalender**). Erwähne, dass der Kalender mit Mittag/Abend gefüllt ist. Keine vollständigen Rezepte mehr in den Chat schreiben — sie stehen in Mealie.

### 7. History aktualisieren

Nach finaler Bestätigung (nicht vor Zufriedenheitsabfrage): Hänge an `history.md` einen neuen Block an mit:
- Kalenderwoche + Startdatum
- Pro Tag: Datum, Gericht, Länderküche, Haupt-Protein/Hauptzutat

Einträge älter als ~8 Wochen dürfen entfernt werden.

### 8. Favoriten: Hinweis statt sofortiges Speichern

Alle neuen Gerichte liegen durch Step 6a bereits als `aktuell` in Mealie. Favoriten werden **erst nach dem Kochen** festgelegt — wenn der Nutzer weiß, ob ein Gericht wirklich gut war. Sage daher am Ende nur kurz:

> „Die Rezepte stehen in Mealie (Tag `aktuell`). Wenn nächste Woche eines davon ein Volltreffer war, sag mir Bescheid — dann mache ich es zum Favoriten."

Das eigentliche Promoten passiert dann in **Step 0** des nächsten Laufs (`promote`). Nicht hier vorab speichern.

## Mealie-Integration

Alles lebt in der Mealie-Instanz des Nutzers (Base-URL kommt aus `mealie.json`, z. B. `https://mealie.example.com`). Zugang/Token: `mealie.json` im Skill-Verzeichnis (lokales Secret, nicht teilen/committen). Helfer-Skript: `mealie_api.py` (nur stdlib). **Das Skript macht die gesamte API-Arbeit** — das Modell liefert nur JSON über stdin.

Zwei Tags strukturieren den Pool:
- **`aktuell`** = Rezepte der laufenden Woche (kurzfristig, werden aufgeräumt/promotet).
- **`Speiseplan`** = dauerhafte Favoriten.

Befehle (Details + JSON-Formate stehen im Skript-Header und in `mealie-api.md`):

| Zweck | Befehl |
|------|--------|
| Favoriten-Pool zeigen (ohne `aktuell`) | `mealie_api.py list` |
| Wochen-Rezepte zeigen | `mealie_api.py list --tag aktuell` |
| Wochen-Rezepte anlegen (Tag `aktuell`) | `… week-recipes-set` (stdin: `{"recipes":[…]}`) |
| Favorit nach dem Kochen festlegen | `… promote` (stdin: `{"names":[…]}`) |
| Alte Wochen-Rezepte löschen | `… clear-week` |
| Einkaufsliste + Shop-Labels setzen | `… shopping-set` (stdin: `{"list","items":[{name,label}]}`) |
| Wochen-Kalender füllen (Mittag/Abend) | `… mealplan-set` (stdin: `{"replace":true,"entries":[{date,entryType,recipe\|title,text}]}`) |
| Einzelnes Rezept anlegen (selten) | `… add` (stdin: ein Rezept-JSON) |

Hintergrund Rezepte: robuster Weg POST(Name) → GET → Felder setzen → PUT; fehlende Tags/Kategorien/Labels werden automatisch erstellt. Pfad-Unterschiede (`households` vs `groups`) erkennt das Skript selbst.

Details und Hintergründe der API: siehe `mealie-api.md` im Skill-Verzeichnis (nur bei Bedarf lesen — der Normalfall läuft komplett über die Befehle oben).

## History-Format (zum Anhängen)

```
## Woche YYYY-MM-DD
- So DD.MM: Gerichtsname (Länderküche, Hauptzutat, vegetarisch/Fleisch/Fisch)
- Mo DD.MM: …
- Mi DD.MM: …
- Do DD.MM: …
```

## Wichtige Hinweise

- Antworte durchgehend auf Deutsch
- Halte dich an die zwei Fragen (Step 2) + die eine Nicht-Lebensmittel-Frage (Step 6b), stelle keine weiteren Fragen vorab
- Nur wenn etwas in den Antworten des Nutzers wirklich unklar ist, nachfragen
- Rezepte mit konkreten Mengen und Garzeiten, keine Platzhalter
- **Token sparen:** Inhalte EINMAL als JSON erzeugen und an `mealie_api.py` geben; im Chat nur Zusammenfassung + Mealie-Links — keine vollen Rezepte/Listen doppelt ausschreiben. `mealie-api.md` nur bei Problemen lesen, nicht in jedem Lauf.
