#!/usr/bin/env python3
"""Mealie-Helfer fuer den Speiseplan-Skill.

Konfiguration: mealie.json im selben Verzeichnis ({"base_url", "token"}).
Nur Python-Standardbibliothek (urllib), keine externen Pakete noetig.

Das Modell erzeugt die Inhalte EINMAL als JSON; dieses Skript erledigt die
gesamte Mealie-Kommunikation. So bleibt der Chat kurz (nur Zusammenfassung +
Mealie-Link) und die Rezepte/Listen leben in Mealie, wo die Frau sie sieht.

Befehle
=======
  list [--tag NAME] [--exclude-tag NAME]
      Kompakte Pool-Liste. Standard: blendet 'aktuell'-Rezepte aus, damit der
      Favoriten-Pool sauber bleibt.  --tag aktuell  zeigt die Wochen-Rezepte.

  week-recipes-set < plan.json
      Legt die Rezepte einer Woche an, alle mit Tag 'aktuell'.
        {"recipes":[ {name, description?, recipeServings?, prepTime?,
          performTime?, totalTime?, ingredients:[...], instructions:[...],
          day?, tags?:[...]} , ... ]}

  promote < names.json
      Macht Wochen-Rezepte zu Favoriten: Tag 'aktuell' -> 'Speiseplan'.
        {"names":["Gericht A", ...]}   ODER   {"slugs":["slug-a", ...]}

  clear-week
      Loescht ALLE 'aktuell'-Rezepte (Aufraeumen vor einem neuen Plan).
      Bereits promotete Favoriten (ohne 'aktuell') bleiben erhalten.

  shopping-set < items.json
      Befuellt EINE persistente Einkaufsliste mit Shop-Labels.
        {"list":"Wocheneinkauf", "mode":"replace"|"append",
         "items":[ {"name":"200 g De-Cecco-Penne","label":"Rewe-Edeka"},
                   {"name":"1 kg Karotten","label":"Aldi"} , ... ]}
      mode 'replace' (Standard) baut die Liste neu auf; 'append' haengt nur an
      (nutzen, wenn manuell hinzugefuegte Artikel der Frau erhalten bleiben sollen).

  mealplan-set < days.json            (Wochen-Kalender / Meal-Planner)
        {"replace":true, "entries":[
           {"date":"YYYY-MM-DD","entryType":"dinner","recipe":"<Name|slug>"},
           {"date":"YYYY-MM-DD","entryType":"lunch","recipe":"<Vortagsgericht>"},
           {"date":"YYYY-MM-DD","entryType":"lunch","title":"Frischer Salat",
            "text":"..."} , ... ]}
      entryType: dinner | lunch | breakfast | side.
      Pro Eintrag ENTWEDER "recipe" (verlinktes Rezept) ODER "title"/"text"
      (reine Notiz, z.B. fuer einen frischen Salat ohne eigenes Rezept).
      Reste-Mittagessen referenzieren einfach das "recipe" des Vortags (Link).
      replace (Default true): loescht zuerst alle vorhandenen Kalender-Eintraege
      im Datumsbereich der Eingabe [min(date)..max(date)], damit ein erneuter
      Lauf nicht dupliziert. replace:false haengt nur an (manuell ergaenzte
      Eintraege der Frau bleiben dann erhalten).

Hintergrund Rezepte: Mealie akzeptiert kein partielles PATCH mit nackten
Zutaten-Strings (500). Robust ist: POST (Name) -> GET (volles Objekt) ->
Felder setzen -> PUT. Das kapseln 'add'/'week-recipes-set'.

Hinweis Versions-Pfade: Shopping-Listen und Mealplans sind je nach
Mealie-Version unter /api/households/... ODER /api/groups/... erreichbar. Das
Skript erkennt den richtigen Prefix automatisch per GET-Probe.
"""
import json, sys, os, uuid, urllib.request, urllib.error, urllib.parse

# stdin/stdout/stderr auf UTF-8 zwingen. Sonst liest Python (v.a. unter Windows)
# die JSON-Eingabe in der ANSI-Codepage (cp1252): die UTF-8-Bytes von Umlauten
# werden dann zu Mojibake (z. B. 'ü' -> 'Ã¼'), das ungefiltert in Mealie landet.
for _stream in (sys.stdin, sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

CFG = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mealie.json"), encoding="utf-8"))
BASE = CFG["base_url"].rstrip("/")
TOKEN = CFG["token"]

LIST_NAME = "Wocheneinkauf"   # persistente Einkaufsliste
TAG_WEEK = "aktuell"          # Wochen-Rezepte (kurzfristig)
TAG_FAV = "Speiseplan"        # promotete Favoriten


def api(method, path, body=None):
    url = BASE + path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Bearer " + TOKEN)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8")
            return r.status, (json.loads(raw) if raw.strip() else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except urllib.error.URLError as e:
        print(f"FEHLER: Mealie nicht erreichbar ({e.reason}). LAN/Tailscale verbunden?", file=sys.stderr)
        sys.exit(3)


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------- Versions-Prefix

def _detect_prefix(suffix):
    """Liefert den funktionierenden Prefix ('households' oder 'groups') fuer
    z.B. suffix='shopping/lists' bzw. 'mealplans'."""
    for pref in ("households", "groups"):
        st, _ = api("GET", f"/api/{pref}/{suffix}?perPage=1")
        if st == 200:
            return pref
    die(f"Konnte API-Pfad fuer '{suffix}' nicht finden (households/groups beide != 200).")


def _labels_base():
    for p in ("/api/groups/labels", "/api/households/labels"):
        st, _ = api("GET", p + "?perPage=1")
        if st == 200:
            return p
    die("Label-Endpunkt nicht gefunden (groups/households).")


# ---------------------------------------------------------------- Rezepte

def cmd_list(args):
    inc = exc = None
    i = 0
    while i < len(args):
        if args[i] == "--tag" and i + 1 < len(args):
            inc = args[i + 1].lower(); i += 2
        elif args[i] == "--exclude-tag" and i + 1 < len(args):
            exc = args[i + 1].lower(); i += 2
        else:
            i += 1
    if inc is None and exc is None:
        exc = TAG_WEEK.lower()          # Standard: Wochen-Rezepte ausblenden

    items, page = [], 1
    while True:
        st, d = api("GET", f"/api/recipes?page={page}&perPage=100&orderBy=name&orderDirection=asc")
        if st != 200:
            die(f"FEHLER {st}: {d}")
        items += d["items"]
        if page >= d["total_pages"] or not d["items"]:
            break
        page += 1

    def tagnames(r):
        return {t["name"].lower() for t in (r.get("tags") or [])}
    if inc is not None:
        items = [r for r in items if inc in tagnames(r)]
    if exc is not None:
        items = [r for r in items if exc not in tagnames(r)]

    label = f"Tag={inc}" if inc else (f"ohne Tag '{exc}'" if exc else "alle")
    print(f"# Mealie-Pool ({label}): {len(items)} Rezepte\n")
    for r in items:
        tags = ",".join(t["name"] for t in (r.get("tags") or [])) or "-"
        cats = ",".join(c["name"] for c in (r.get("recipeCategory") or [])) or "-"
        last = (r.get("lastMade") or "")[:10] or "nie"
        print(f"- {r['name']} | {r.get('totalTime') or '?'} | "
              f"{r.get('recipeServings') or '?'} Port. | Tags: {tags} | Kat: {cats} | "
              f"zuletzt: {last} | slug: {r['slug']}")


def resolve_organizer(kind, names):
    """kind: 'tags' oder 'categories'. Liefert Liste passender Objekte; legt fehlende an."""
    if not names:
        return []
    st, d = api("GET", f"/api/organizers/{kind}?perPage=200")
    existing = {t["name"].lower(): t for t in (d.get("items", []) if st == 200 else [])}
    out = []
    for name in names:
        obj = existing.get(name.lower())
        if not obj:
            cst, cobj = api("POST", f"/api/organizers/{kind}", {"name": name})
            if cst in (200, 201) and isinstance(cobj, dict):
                obj = cobj
            else:
                print(f"  ! {kind} '{name}' konnte nicht angelegt werden ({cst}) - uebersprungen", file=sys.stderr)
                continue
        out.append(obj)
    return out


def create_recipe(spec):
    """Legt EIN Rezept robust an (POST -> GET -> PUT). Liefert slug."""
    name = spec["name"]
    st, slug = api("POST", "/api/recipes", {"name": name})
    if st not in (200, 201):
        die(f"FEHLER beim Anlegen von '{name}' ({st}): {slug}")
    slug = slug if isinstance(slug, str) else slug.get("slug")
    slug = str(slug).strip('"')

    st, rec = api("GET", f"/api/recipes/{slug}")
    if st != 200:
        die(f"FEHLER beim Laden ({st}): {rec}")

    rec["description"] = spec.get("description", "")
    if spec.get("recipeServings") is not None:
        rec["recipeServings"] = float(spec["recipeServings"])
    for k in ("prepTime", "performTime", "totalTime", "orgURL"):
        if spec.get(k):
            rec[k] = spec[k]

    rec["recipeIngredient"] = [{
        "quantity": None, "unit": None, "food": None, "referencedRecipe": None,
        "note": t, "display": t, "title": "", "originalText": t,
        "referenceId": str(uuid.uuid4()),
    } for t in spec.get("ingredients", [])]

    rec["recipeInstructions"] = [{
        "id": str(uuid.uuid4()), "title": "", "summary": "", "text": t,
        "ingredientReferences": [],
    } for t in spec.get("instructions", [])]

    tags = resolve_organizer("tags", spec.get("tags", []))
    cats = resolve_organizer("categories", spec.get("categories", []))
    if tags:
        rec["tags"] = tags
    if cats:
        rec["recipeCategory"] = cats

    st, _ = api("PUT", f"/api/recipes/{slug}", rec)
    if st != 200:
        die(f"FEHLER beim Speichern von '{name}' ({st})")
    return slug


def cmd_add():
    spec = json.load(sys.stdin)
    slug = create_recipe(spec)
    print(f"OK: '{spec['name']}' angelegt -> {BASE}/g/home/r/{slug}")


def cmd_week_recipes_set():
    data = json.load(sys.stdin)
    recipes = data.get("recipes", [])
    if not recipes:
        die("Keine Rezepte in der Eingabe (erwartet {\"recipes\":[...]}).")
    for spec in recipes:
        tags = list(spec.get("tags", []))
        if TAG_WEEK.lower() not in {t.lower() for t in tags}:
            tags.append(TAG_WEEK)
        spec["tags"] = tags
        slug = create_recipe(spec)
        print(f"OK [aktuell]: '{spec['name']}' -> {BASE}/g/home/r/{slug}")
    print(f"\n{len(recipes)} Wochen-Rezepte in Mealie (Tag '{TAG_WEEK}').")


def _all_recipes():
    items, page = [], 1
    while True:
        st, d = api("GET", f"/api/recipes?page={page}&perPage=100")
        if st != 200:
            die(f"FEHLER {st}: {d}")
        items += d["items"]
        if page >= d["total_pages"] or not d["items"]:
            break
        page += 1
    return items


def cmd_promote():
    data = json.load(sys.stdin)
    slugs = list(data.get("slugs", []))
    names = [n.lower() for n in data.get("names", [])]
    if names:
        for r in _all_recipes():
            if r["name"].lower() in names:
                slugs.append(r["slug"])
    if not slugs:
        die("Keine passenden Rezepte gefunden (names/slugs pruefen).")

    fav = resolve_organizer("tags", [TAG_FAV])
    for slug in slugs:
        st, rec = api("GET", f"/api/recipes/{slug}")
        if st != 200:
            print(f"  ! {slug}: laden fehlgeschlagen ({st})", file=sys.stderr); continue
        kept = [t for t in (rec.get("tags") or []) if t["name"].lower() != TAG_WEEK.lower()]
        names_kept = {t["name"].lower() for t in kept}
        for f in fav:
            if f["name"].lower() not in names_kept:
                kept.append(f)
        rec["tags"] = kept
        st, _ = api("PUT", f"/api/recipes/{slug}", rec)
        if st == 200:
            print(f"OK: '{rec['name']}' -> Favorit ({TAG_FAV})")
        else:
            print(f"  ! {slug}: speichern fehlgeschlagen ({st})", file=sys.stderr)


def cmd_clear_week():
    n = 0
    for r in _all_recipes():
        if TAG_WEEK.lower() in {t["name"].lower() for t in (r.get("tags") or [])}:
            st, _ = api("DELETE", f"/api/recipes/{r['slug']}")
            if st in (200, 204):
                n += 1; print(f"geloescht: {r['name']}")
            else:
                print(f"  ! {r['slug']}: loeschen fehlgeschlagen ({st})", file=sys.stderr)
    print(f"\n{n} '{TAG_WEEK}'-Rezepte entfernt.")


# ---------------------------------------------------------------- Einkaufsliste

def _get_or_create_list(pref, name):
    st, d = api("GET", f"/api/{pref}/shopping/lists?perPage=100")
    if st != 200:
        die(f"Shopping-Listen laden fehlgeschlagen ({st}): {d}")
    for it in d.get("items", []):
        if it["name"].lower() == name.lower():
            return it["id"]
    st, obj = api("POST", f"/api/{pref}/shopping/lists", {"name": name})
    if st not in (200, 201):
        die(f"Liste '{name}' anlegen fehlgeschlagen ({st}): {obj}")
    return obj["id"]


def _get_or_create_labels(needed):
    """needed: Menge von Label-Namen. Liefert {name.lower(): id}."""
    if not needed:
        return {}
    base = _labels_base()
    st, d = api("GET", base + "?perPage=200")
    existing = {t["name"].lower(): t["id"] for t in (d.get("items", []) if st == 200 else [])}
    out = {}
    for name in needed:
        key = name.lower()
        if key in existing:
            out[key] = existing[key]; continue
        st, obj = api("POST", base, {"name": name})
        if st in (200, 201) and isinstance(obj, dict):
            out[key] = obj["id"]
        else:
            print(f"  ! Label '{name}' nicht anlegbar ({st})", file=sys.stderr)
    return out


def cmd_shopping_set():
    data = json.load(sys.stdin)
    name = data.get("list", LIST_NAME)
    mode = data.get("mode", "replace")
    items = data.get("items", [])
    if not items:
        die("Keine Artikel (erwartet {\"items\":[{name,label}]}).")

    pref = _detect_prefix("shopping/lists")
    list_id = _get_or_create_list(pref, name)
    labels = _get_or_create_labels({it["label"] for it in items if it.get("label")})

    if mode == "replace":
        st, det = api("GET", f"/api/{pref}/shopping/lists/{list_id}")
        if st == 200:
            for li in (det.get("listItems") or []):
                api("DELETE", f"/api/{pref}/shopping/items/{li['id']}")

    payload = []
    for it in items:
        entry = {"shoppingListId": list_id, "note": it["name"],
                 "quantity": 0, "isFood": False, "checked": False}
        lid = labels.get((it.get("label") or "").lower())
        if lid:
            entry["labelId"] = lid
        payload.append(entry)

    st, resp = api("POST", f"/api/{pref}/shopping/items/create-bulk", payload)
    if st not in (200, 201):
        # Fallback: einzeln anlegen, falls Bulk-Endpunkt fehlt
        ok = 0
        for entry in payload:
            s, _ = api("POST", f"/api/{pref}/shopping/items", entry)
            ok += 1 if s in (200, 201) else 0
        if ok == 0:
            die(f"Artikel anlegen fehlgeschlagen ({st}): {resp}")
        print(f"OK: {ok}/{len(payload)} Artikel auf '{name}' (einzeln).")
    else:
        print(f"OK: {len(payload)} Artikel auf '{name}' ({mode}).")
    print(f"-> {BASE}/shopping-lists/{list_id}")


# ---------------------------------------------------------------- Mealplan (optional)

def _recipe_id(ref, index):
    """Loest einen slug ODER Namen zu einer recipe-id auf. index = {name/slug.lower(): slug}."""
    slug = index.get(str(ref).lower())
    if not slug:
        return None
    st, rec = api("GET", f"/api/recipes/{urllib.parse.quote(slug)}")
    return rec["id"] if st == 200 else None


def _clear_mealplan_range(pref, start, end):
    """Loescht alle Mealplan-Eintraege im Bereich [start..end] (inkl.)."""
    st, d = api("GET", f"/api/{pref}/mealplans?start_date={start}&end_date={end}&perPage=200")
    if st != 200 or not isinstance(d, dict):
        print(f"  ! Bestehende Kalender-Eintraege nicht ladbar ({st}) - ueberspringe Replace", file=sys.stderr)
        return 0
    n = 0
    for it in d.get("items", []):
        s, _ = api("DELETE", f"/api/{pref}/mealplans/{it['id']}")
        if s in (200, 204):
            n += 1
    return n


def cmd_mealplan_set():
    data = json.load(sys.stdin)
    entries = data.get("entries", [])
    if not entries:
        die("Keine Eintraege (erwartet {\"entries\":[...]}).")
    pref = _detect_prefix("mealplans")

    if data.get("replace", True):
        dates = [e["date"] for e in entries if e.get("date")]
        if dates:
            removed = _clear_mealplan_range(pref, min(dates), max(dates))
            print(f"Replace: {removed} vorhandene Kalender-Eintraege im Bereich entfernt.")

    index = None
    ok = 0
    for e in entries:
        body = {"date": e["date"], "entryType": e.get("entryType", "dinner")}
        if e.get("recipe"):
            if index is None:  # Name/slug-Index einmal aufbauen
                index = {}
                for r in _all_recipes():
                    index[r["slug"].lower()] = r["slug"]
                    index[r["name"].lower()] = r["slug"]
            rid = _recipe_id(e["recipe"], index)
            if rid:
                body["recipeId"] = rid
            else:
                print(f"  ! Rezept '{e['recipe']}' nicht gefunden - uebersprungen", file=sys.stderr); continue
        else:
            body["title"] = e.get("title", "")
            body["text"] = e.get("text", "")
        st, _ = api("POST", f"/api/{pref}/mealplans", body)
        if st in (200, 201):
            ok += 1
        else:
            print(f"  ! {e['date']}: anlegen fehlgeschlagen ({st})", file=sys.stderr)
    print(f"OK: {ok}/{len(entries)} Mealplan-Eintraege.")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    rest = sys.argv[2:]
    if cmd == "list":
        cmd_list(rest)
    elif cmd == "add":
        cmd_add()
    elif cmd == "week-recipes-set":
        cmd_week_recipes_set()
    elif cmd == "promote":
        cmd_promote()
    elif cmd == "clear-week":
        cmd_clear_week()
    elif cmd == "shopping-set":
        cmd_shopping_set()
    elif cmd == "mealplan-set":
        cmd_mealplan_set()
    else:
        print(__doc__); sys.exit(2)
