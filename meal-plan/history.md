# Meal-Plan History

Chronik der vergangenen Speisepläne zur Vermeidung von Wiederholungen und
Sicherstellung von Abwechslung. Neueste Einträge oben.

Der Skill liest diese Datei zu Beginn jedes Laufs, vermeidet Gerichte/Hauptzutaten
der letzten ~3–4 Wochen und hängt nach jeder Bestätigung einen neuen Block an.
Einträge älter als ~8 Wochen dürfen entfernt werden.

> Diese Datei startet leer. Sie füllt sich automatisch über die Zeit. Format der
> anzuhängenden Blöcke (ein Eintrag pro gekochtem Tag):

```
## Woche YYYY-MM-DD
- So DD.MM: Gerichtsname (Länderküche, Hauptzutat, vegetarisch/Fleisch/Fisch)
- Mo DD.MM: …
- Mi DD.MM: …
- Do DD.MM: …
```
