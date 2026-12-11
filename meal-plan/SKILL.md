---
name: meal-plan
description: Erstelle einen Speiseplan für einen definierten Zeitraum mit Einkaufsliste und detaillierten Rezepten. Berücksichtigt Saisonalität und sorgt über Wochen hinweg für Abwechslung durch eine Meal-History.
---

# Speiseplan-Skill

Hilft dem Nutzer, einen Wochen-/Mehrtages-Speiseplan zu erstellen. Immer auf Deutsch antworten.

## Ablauf

### 0. Favoriten aufnehmen — NACH dem Kochen (wenn der Nutzer welche nennt)

Favoriten werden **nachträglich** aufgenommen: Wenn der Nutzer ein Gericht der **letzten Woche** lobt („das X war super, nimm es auf"), muss das vollständige Rezept **nicht** rekonstruiert werden — es liegt bereits in Mealie mit Tag `aktuell` (siehe Step 6). Mach es so:

1. Zeige **alle** Wochen-Rezepte: `python ~/.claude/skills/meal-plan/mealie_api.py list --tag aktuell`. Das umfasst **Abend- UND Mittagsgerichte** (z. B. eigenständige Salat-/Bowl-Rezepte). Biete jedes davon als Favoriten-Kandidat an — **Mittagsgerichte nicht vergessen**, nicht nur Abendessen.
2. Promote die genannten Gerichte (Tag `aktuell` → `Speiseplan`):
   ```
   echo '{"names":["Gericht A","Gericht B"]}' | python ~/.claude/skills/meal-plan/mealie_api.py promote
   ```
   Damit bleiben sie dauerhaft als Favoriten im Pool; nicht promotete `aktuell`-Rezepte werden beim nächsten Plan automatisch aufgeräumt (Step 1).

### 1. History lesen + Mealie-Pool laden + Woche aufräumen (zuerst!)

1. Lies `history.md` im Skill-Verzeichnis (`~/.claude/skills/meal-plan/history.md`). Merke dir die Gerichte und Hauptzutaten der letzten ~4 Wochen, um sie im neuen Plan zu vermeiden und für Küchen-Abwechslung zu sorgen.
2. Lade den **Favoriten-Pool**: `python ~/.claude/skills/meal-plan/mealie_api.py list`. Das blendet `aktuell`-Rezepte automatisch aus → du siehst nur die echten Favoriten, aus denen du mischst.
3. Lies `banned.md` im Skill-Verzeichnis (`~/.claude/skills/meal-plan/banned.md`). Merke dir die verbotenen Zutaten — sie dürfen in **keinem** Plan vorkommen (siehe Step 4).
4. Lies `inventar.md` im Skill-Verzeichnis (`~/.claude/skills/meal-plan/inventar.md`) — die **frischen Lebensmittel, die schon da sind** (Gemüse, Käse, Eier, Milchprodukte …). Sie sollen im Plan **möglichst vollständig verbraucht** werden (siehe Step 4). Merke dir das `Stand:`-Datum. Ist die Datei leer/fehlt, entfällt die Inventar-Logik einfach.
5. **Wenn der Nutzer keine Favoriten mehr promoten will:** räume die alten Wochen-Rezepte auf: `python ~/.claude/skills/meal-plan/mealie_api.py clear-week`. (Erst NACH Step 0, damit nichts verloren geht, das noch promotet werden soll.)

### 2. Kontext einholen

Stelle exakt **diese zwei Fragen** mit AskUserQuestion (keine weiteren Fragen):

1. **Zeitraum:** "Von wann bis wann soll der Plan gehen?"
2. **Besonderheiten:** "Gibt es Tage mit Besonderheiten (kein Essen, mehr Gäste, Einladungen, Events)?"

**Einzige Zusatzfrage — Wochenend-Mittag:** Liegt ein Samstag/Sonntag im Zeitraum, frage danach (eine weitere AskUserQuestion, **eine** Frage pro Wochenendtag oder eine gemeinsame, je nachdem was kompakter ist): „Was soll es am Sa/So mittags geben?" mit den Optionen
- **Reste** → Vorabend mit 4 Portionen kochen und Reste einplanen
- **Richtiges Rezept** → ein vollständiges Mittagsgericht mit eigenem Mealie-Rezept (kein bloßer Notiz-Salat)
- **Nichts / auswärts** → kein Eintrag

Diese Frage ist gewollt (der Nutzer hat sie ausdrücklich gewünscht), obwohl sonst so wenig wie möglich gefragt wird.

**Explizit NICHT fragen nach:**
- Allergenen, Unverträglichkeiten, Ernährungseinschränkungen
- Küchen-/Geschmackspräferenzen → Default: bunte Mischung über verschiedene Länderküchen
- Zeitbudget → Default: 30–45 Min Wochentage, aufwändiger am Wochenende
- Wanderungen/Lunchpakete (außer der Nutzer erwähnt das explizit in "Besonderheiten")

### 3. Rahmenbedingungen (stehen fest)

- **2 Personen**, aber **4 Portionen** kochen, wenn am Folgetag Reste-Mittagessen sinnvoll ist
- **Dienstag = Takeaway-Tag** → immer ohne Abendessen-Planung, **außer** der Nutzer erwähnt unter "Besonderheiten" ausdrücklich, dass Di gekocht wird
- **Mittagessen:**
  - **Reste vom Vortag**, wo sinnvoll (dafür abends 4 Portionen kochen)
  - **Werktage ohne Reste = Takeaway** (der Nutzer isst dann auf der Arbeit). **Keine** Lückenfüller-Salate/Bowls mehr einplanen und keine Salat-Zutaten auf die Einkaufsliste — das ist bewusst so und wird über die nächsten Wochen evaluiert.
  - **Wochenende** → wie in Step 2 beantwortet (Reste / richtiges Rezept / nichts)
- Frühstück wird **nicht** geplant
- Wochenende: gerne aufwändiger; Wochentage: schnell (30–45 Min), gesund
- **Überwiegend vegetarisch**, 1–2 Fleisch-/Fischgerichte pro Woche OK
- **Einkauf nur einmal** am Planungsstart → Fisch/Fleisch früh in der Woche einplanen (max. 2–3 Tage Kühlschrank); empfindliches Gemüse früh, robustes später
- Gut ausgestattete Küche, erfahrene Köche → auch anspruchsvollere Techniken OK
- **Saisonalität beachten:** Heutiges Datum prüfen und saisonale Zutaten nutzen (z.B. April: Spargel, Bärlauch, Radieschen; Oktober: Kürbis, Pilze, Kohl; usw.)

### 4. Plan entwerfen — Mix aus bekannt + neu

- **Verbotene Zutaten (harte Regel):** Schlage **niemals** eine Zutat aus `banned.md` vor — weder in neuen Gerichten noch bei der Auswahl von Pool-Favoriten (anhand ihrer bekannten Hauptzutat; kein tiefes Rezept-Fetch nötig). Im Zweifel das Gericht weglassen oder eine erlaubte Alternative wählen.
- **Mischung bekannt/neu — Übergewicht auf FAVORITEN:** Pro Woche **genau 1 neues Abendgericht** (✨), **alle übrigen Abendessen sind Favoriten** (🟢) aus dem Mealie-Pool. Hintergrund: Der Pool ist inzwischen groß genug, und der Nutzer will seine Favoriten öfter essen.
  - **Einzige Ausnahme:** Wenn ein größerer Inventar-Posten (siehe unten) sich mit **keinem** passenden Favoriten sinnvoll verbrauchen lässt, ist ein **2. neues Gericht** erlaubt. Im Plan kurz begründen („✨ #2 wegen 1 kg Rote Bete").
  - Ein Wochenend-Mittagsgericht mit eigenem Rezept (Step 2) zählt **nicht** zu dieser Quote — dafür gern auch Pool-Rezepte nehmen.
- Wähle bekannte Rezepte nur, wenn sie passen: **Saison**, **Länderküchen-Abwechslung** und **nicht** in den letzten 3–4 Wochen laut `history.md` gekocht. (Für Party-/Gäste-Rezepte mit 12 Portionen und Plätzchen gilt: nicht für den normalen Wochenplan verwenden.)
- **Inventar verbrauchen (`inventar.md`):** Was dort steht, ist **schon da** und soll aufgebraucht werden, bevor es schlecht wird.
  - Wähle Favoriten bewusst so, dass sie Inventar-Posten verbrauchen, und **passe sie leicht an**, wenn das hilft (Gemüse tauschen/ergänzen, Beilage ändern — z. B. Japchae mit Rotkohl statt Spinat). Das neue Gericht gezielt auf die **schwer verwertbaren** Reste ausrichten.
  - **Empfindliches zuerst** (Blattgemüse, Kräuter, Frühlingszwiebeln, Joghurt, offener Käse) früh in der Woche, **Robustes** (Kartoffeln, Karotten, Rote Bete, Kohl, Zwiebeln, Knoblauch) darf später kommen.
  - Kleinmengen/Aromaten (Ingwer, Chili, Knoblauch, Schalotten, Käsereste) einfach dort einbauen, wo sie passen — sie müssen kein Gericht tragen.
  - Inventar hat **keinen** Vorrang vor Saison, Abwechslung oder `banned.md`. Wenn sich etwas nicht sinnvoll verwerten lässt, im Plan ehrlich sagen, was übrig bleibt.
- Vermeide Gerichte und Haupt-Proteine/Hauptzutaten, die laut `history.md` in den letzten 3–4 Wochen schon auf dem Tisch waren
- Variiere Länderküchen bewusst (italienisch, asiatisch, indisch, orientalisch, deutsch/regional-saisonal, mexikanisch, französisch, japanisch, …)
- Achte auf Resteverwertungs-Logik (was wärmt gut auf? was nicht?)
- Für **bekannte** Rezepte: nutze die in Mealie gespeicherten Details (`GET /api/recipes/{slug}`) als Basis. **Überarbeite sie still, wenn sie schwach sind** — lückenhafte/fehlende Schritte, fehlende Mengen, oder KI-Artefakte im Namen (z. B. „… mindestens -20 % Kalorien …") — bevor du sie präsentierst. Präsentiere immer ein vollständiges, sauberes Rezept.

### 5. Plan vorstellen

Präsentiere den Entwurf kompakt und strukturiert:
- Pro Tag: Gericht + kurze Beschreibung + Zeitangabe + Portionenzahl
- Markiere die **Herkunft** je Gericht: 🟢 = bekannt aus Mealie, ✨ = neu
- Hinweise zur Resteverwertung
- **Inventar-Bilanz:** kurz, welche Inventar-Posten in welchem Gericht verbraucht werden und was voraussichtlich **übrig bleibt**. Nenne das `Stand:`-Datum von `inventar.md`; ist es älter als ~4 Tage, weise darauf hin („Inventar vom … — noch aktuell?").
- Einkaufs-Timing-Hinweise (besonders für Fisch/Fleisch und empfindliches Gemüse)

Dann fragen: "Bist du mit der Auswahl zufrieden oder sollen wir etwas ändern?"

**Feedback-Schleife für verbotene Zutaten:** Wenn der Nutzer eine **Zutat** ablehnt (nicht nur ein einzelnes Gericht), frage kurz nach, ob das ein **dauerhaftes** Verbot sein soll (vs. ein einmaliger Tausch nur für diese Woche). Bei dauerhaftem Verbot: hänge die Zutat an `banned.md` (unter `## Verboten`) an und plane den betroffenen Slot neu. Bei einmaligem Tausch: nur diese Woche ersetzen, `banned.md` unverändert lassen.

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
Rezepte vollständig ausformulieren (konkrete Mengen, Temperaturen, Garzeiten — keine Platzhalter, keine bloßen Links). Das gilt auch für ein **Wochenend-Mittagsgericht** („Richtiges Rezept" aus Step 2): es bekommt ein vollständiges Rezept, damit klar ist, wie es zubereitet wird. Bekannte Favoriten (🟢), die schon im Pool sind, **nicht** erneut anlegen — **außer** du hast sie für das Inventar spürbar angepasst: dann die angepasste Version als eigenes `aktuell`-Rezept mit leicht abgewandeltem Namen anlegen (z. B. „Japchae mit Rotkohl"), damit die Zubereitung in Mealie zur Woche passt. Den Pool-Favoriten selbst nicht überschreiben. Die Tag-Zuordnung (welches Gericht an welchem Tag) wird **nicht** am Rezept gespeichert — sie wird erst in **6d** über das `date`-Feld in den Kalender geschrieben. (Merk dir die Tag→Gericht-Zuordnung aus deinem Plan für 6d.)

**6b. Vorrats-Check + Nicht-Lebensmittel abfragen** (genau hier, in **einer** AskUserQuestion-Runde mit zwei Fragen):

1. **Vorrats-Check (gegen `pantry.md`):** Lies `pantry.md` im Skill-Verzeichnis. Gleiche die Zutaten der Woche dagegen ab. Alles, was dort als Vorrat gelistet ist (Öle, Essige, Asia-/Würzsaucen wie **Sesamöl/Sojasauce/Mirin**, Grundgewürze, Honig, Senf, Mehl/Zucker, Brühe …), kommt **standardmäßig NICHT** auf die Einkaufsliste. Liste die in **dieser** Woche tatsächlich benötigten Vorrats-Artikel kurz als Multi-Select auf und frage: „Diese Sachen setze ich als Vorrat voraus — fehlt etwas davon (kommt dann mit auf die Liste)?" Nur die als fehlend markierten Artikel landen in 6c auf der Liste.
2. **Nicht-Lebensmittel:** „Sollen Drogerie-/Haushaltsartikel mit auf die Einkaufsliste (Toilettenpapier, Spülmittel, …)?" Antworten mit übernehmen.

Wenn der Nutzer sagt, ein Vorrat soll dauerhaft anders behandelt werden („X habe ich immer da" / „X bitte immer mitkaufen"), `pantry.md` entsprechend pflegen.

**6c. Einkaufsliste mit Shop-Labels anlegen.** Es kommen nur **frische/zu kaufende** Zutaten auf die Liste — **Vorräte aus `pantry.md` werden weggelassen**, außer der Nutzer hat sie in 6b als fehlend markiert. **Inventar-Posten aus `inventar.md` werden verrechnet:** nur die **Differenz** kaufen (Rezept braucht 1,5 kg Kartoffeln, 1 kg da → „500 g Kartoffeln"). Bei Inventar mit „Menge offen" (z. B. Parmesan) davon ausgehen, dass es reicht, und nichts kaufen. Teile **jeden** Artikel einem Shop zu und setze das passende `label`:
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
- **Mittagessen:**
  - **Reste vom Vortag** → verlinke das **Rezept des Vortagsgerichts**: `{"date","entryType":"lunch","recipe":"<Vortagsgericht>"}` (anklickbar im Kalender).
  - **Werktag ohne Reste** → Notiz `{"date","entryType":"lunch","title":"Takeaway","text":"keine Reste – auswärts essen"}`.
  - **Wochenende** → je nach Antwort aus Step 2: Reste (Rezept-Link wie oben), **eigenes Mittagsrezept** (`"recipe":"<Name aus 6a>"`) oder **gar kein Eintrag**.
  - **Keine** Salat-/Bowl-Notizen mehr. Ein Mittagseintrag ist entweder ein Rezept-Link oder „Takeaway" — nie eine Notiz, bei der unklar ist, wie man sie zubereitet.
- Nutze die **exakten Rezeptnamen** aus 6a (bzw. die Pool-Namen der 🟢-Favoriten). `recipe` akzeptiert Name **oder** slug.

```
echo '{"replace":true,"entries":[
  {"date":"2026-06-22","entryType":"dinner","recipe":"Gericht A"},
  {"date":"2026-06-23","entryType":"lunch","recipe":"Gericht A"},
  {"date":"2026-06-23","entryType":"dinner","recipe":"Gericht B"},
  {"date":"2026-06-24","entryType":"lunch","title":"Takeaway","text":"keine Reste – auswärts essen"}
]}' | python ~/.claude/skills/meal-plan/mealie_api.py mealplan-set
```
`replace:true` (Default) baut den Kalender im betroffenen Datumsbereich jede Woche neu auf (idempotent — erneuter Lauf dupliziert nicht). Nur wenn manuell ergänzte Kalender-Einträge erhalten bleiben sollen → `replace:false`.

**6e. Im Chat NUR kurz zusammenfassen:** pro Tag eine Zeile (Gericht + Herkunft 🟢/✨), Reste-/Timing-Hinweise, und die Mealie-Links (Rezepte-Pool gefiltert auf `aktuell`, Einkaufsliste, **Meal-Planner/Kalender**). Erwähne, dass der Kalender mit Mittag/Abend gefüllt ist. Keine vollständigen Rezepte mehr in den Chat schreiben — sie stehen in Mealie.

### 7. History aktualisieren

Nach finaler Bestätigung (nicht vor Zufriedenheitsabfrage): Hänge an `history.md` einen neuen Block an mit:
- Kalenderwoche + Startdatum
- Pro Tag: Datum, Gericht, Länderküche, Haupt-Protein/Hauptzutat

Einträge älter als ~8 Wochen dürfen entfernt werden.

### 7b. Inventar aktualisieren

Ebenfalls nach finaler Bestätigung: Schreibe `inventar.md` so um, dass es den **voraussichtlichen Stand nach dieser Woche** zeigt:
- Verbrauchte Mengen abziehen (1 kg Karotten, 600 g verplant → „ca. 400 g"); komplett verplante Posten streichen.
- Posten mit „Menge offen", die im Plan vorkommen, behalten und mit „(angebrochen)" markieren — streichen nur, wenn der Plan sie sicher aufbraucht.
- **Nichts hinzufügen** (auch keine Einkaufs-Überhänge) — neue Bestände trägt der Nutzer ein, wenn er neu Inventur macht.
- `Stand:` auf das heutige Datum setzen und darunter vermerken: „nach Planung Woche YYYY-MM-DD (geschätzt)".

Wenn der Nutzer später eine neue Inventarliste liefert (z. B. aus der Claude-App), ersetzt sie die Datei komplett.

### 8. Favoriten: Hinweis statt sofortiges Speichern

Alle neuen Gerichte liegen durch Step 6a bereits als `aktuell` in Mealie. Favoriten werden **erst nach dem Kochen** festgelegt — wenn der Nutzer weiß, ob ein Gericht wirklich gut war. Sage daher am Ende nur kurz:

> „Die Rezepte stehen in Mealie (Tag `aktuell`). Wenn nächste Woche eines davon ein Volltreffer war, sag mir Bescheid — dann mache ich es zum Favoriten."

Das eigentliche Promoten passiert dann in **Step 0** des nächsten Laufs (`promote`). Nicht hier vorab speichern.

## Alt-Rezepte importieren (auf Anfrage)

Wird ausgelöst, wenn der Nutzer **alte/eigene Rezepte** zum Aufnehmen liefert (egal welches Format). Läuft **außerhalb** des normalen Wochenplan-Ablaufs. Vorgehen:

1. **Parsen** — Rezept(e) in beliebigem Format einlesen.
2. **Prüfen & normalisieren** — auf Vollständigkeit/Konsistenz achten: konkrete Mengen, sinnvoll geordnete Schritte, plausible Zeiten (`prepTime`/`performTime`/`totalTime`), KI-Artefakte aus Namen entfernen (z. B. „… mindestens -20 % Kalorien …"). Lücken still ergänzen.
3. **Vorstellen** — das vollständige normalisierte Rezept (Zutaten + Schritte) im Chat zur Freigabe zeigen — **immer nur ein Rezept auf einmal**.
4. **Nach Freigabe als Favorit pushen** (direkt in den `Speiseplan`-Pool):
   ```
   echo '{"name":"…","tags":["Speiseplan"],"recipeServings":…,"ingredients":["Menge + Zutat","…"],"instructions":["Schritt 1 …","Schritt 2 …"]}' | python ~/.claude/skills/meal-plan/mealie_api.py add
   ```
   `tags:["Speiseplan"]` macht es direkt zum dauerhaften Favoriten (fehlende Tags werden automatisch erstellt).
5. **Nächstes Rezept** — zurück zu Schritt 3, bis alle abgearbeitet sind.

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
| Einzelnes Rezept anlegen (selten) | `… add` (stdin: ein Rezept-JSON; mit `"tags":["Speiseplan"]` direkt als Favorit) |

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
- Halte dich an die zwei Fragen (Step 2, plus die Wochenend-Mittag-Frage, falls ein Wochenende im Zeitraum liegt) + die Vorrats-/Nicht-Lebensmittel-Runde (Step 6b), stelle keine weiteren Fragen vorab
- Nur wenn etwas in den Antworten des Nutzers wirklich unklar ist, nachfragen
- Rezepte mit konkreten Mengen und Garzeiten, keine Platzhalter
- **Token sparen:** Inhalte EINMAL als JSON erzeugen und an `mealie_api.py` geben; im Chat nur Zusammenfassung + Mealie-Links — keine vollen Rezepte/Listen doppelt ausschreiben. `mealie-api.md` nur bei Problemen lesen, nicht in jedem Lauf.
