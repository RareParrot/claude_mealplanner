# Meal-Plan Skill (Claude Code + Mealie)

A [Claude Code](https://claude.com/claude-code) **skill** that builds a multi-day meal
plan for you and writes everything — full recipes **and** a labelled shopping list —
straight into your self-hosted [Mealie](https://mealie.io/) instance. It keeps a local
meal **history** to avoid repeats, rotates cuisines for variety, and respects
seasonality.

> The skill itself talks to the user in **German** (it was built for a German-speaking
> household). The code, API and this README are language-neutral — change the prompts in
> `meal-plan/SKILL.md` if you want it to run in another language.

## What it does

- Reads your meal `history.md` + your Mealie favourites pool, then asks just two
  questions (date range + any special days).
- Drafts a plan mixing known favourites with new dishes (mostly vegetarian, seasonal,
  quick on weekdays).
- After you confirm, it writes each recipe into Mealie (tagged `aktuell`) and builds a
  single shopping list with per-store labels — so the recipes and list show up in the
  Mealie web/app, no copy-paste.
- Updates the local history; favourites are promoted later, after you've actually cooked
  and liked a dish.

All Mealie API work is done by `meal-plan/mealie_api.py` (Python **standard library
only** — no pip packages).

## Prerequisites

1. **A running Mealie instance** you can reach from the machine running Claude Code
   (LAN, VPN/Tailscale, or a public reverse-proxy URL — whatever you have).
2. **Claude Code** with access to an **Opus**-class model — either a Claude subscription
   that includes Opus, **or** Anthropic **API** access (set `ANTHROPIC_API_KEY`).
3. **Python 3** on PATH (3.8+; stdlib only, nothing to `pip install`).

## Install

1. Copy the skill folder into your Claude Code skills directory:

   ```bash
   # from the repo root
   cp -r meal-plan ~/.claude/skills/
   ```

   On Windows (PowerShell):

   ```powershell
   Copy-Item -Recurse meal-plan "$env:USERPROFILE\.claude\skills\"
   ```

2. Create your local credentials file from the template:

   ```bash
   cd ~/.claude/skills/meal-plan
   cp mealie.json.example mealie.json
   ```

3. Fill in `mealie.json` (see next section).

4. Smoke-test the connection:

   ```bash
   python ~/.claude/skills/meal-plan/mealie_api.py list
   ```

   With no arguments the script prints its help; `list` should reach Mealie and print
   your recipe pool.

## ⚠️ What you MUST insert before it works

Nothing in this repo contains real credentials. You have to provide them locally:

| Where | What to insert |
|-------|----------------|
| `meal-plan/mealie.json` (created from `.example`) | **`base_url`** — your Mealie URL, e.g. `https://mealie.example.com` |
| `meal-plan/mealie.json` | **`token`** — a Mealie **long-lived API token**: in Mealie go to *Settings → API Tokens*, create one, copy the value |

`mealie.json` is **gitignored** — it must never be committed. If a token ever leaks,
rotate it in Mealie (*Settings → API Tokens*).

**Optional, to match your own setup:**

- **Shopping labels / stores.** The skill labels each shopping item with a store
  (defaults to `Aldi` and `Rewe-Edeka`). Create those labels in Mealie, or edit step 6c
  of `meal-plan/SKILL.md` to use your own stores (or drop labels entirely).
- **Pantry.** `meal-plan/pantry.md` lists staples that are assumed on-hand and kept off
  the shopping list. Edit it for your kitchen.
- **History.** `meal-plan/history.md` ships empty; it fills up automatically as you use
  the skill.
- **Group/household path & recipe links.** `mealie_api.py` auto-detects the
  `households` vs `groups` API path. Convenience links use the group `home`
  (`/g/home/r/…`); adjust if your Mealie group differs.

## Usage

In Claude Code, invoke the skill (e.g. ask for a meal plan, or run `/meal-plan` if your
setup exposes it as a command). The flow:

1. Skill reads `history.md` + your Mealie favourites pool and tidies up last week.
2. Asks **two** questions: the plan's date range, and any special days.
3. Drafts the plan and shows it for confirmation.
4. On confirmation: writes recipes (tag `aktuell`) and the labelled shopping list into
   Mealie, then gives you a short summary + Mealie links.
5. Appends the week to `history.md`. You promote favourites later, once you've cooked them.

### `mealie_api.py` sub-commands

| Command | stdin | Effect |
|---------|-------|--------|
| `list [--tag N] [--exclude-tag N]` | — | Show the pool (hides `aktuell` by default) |
| `add` | one recipe JSON | Create a single recipe (POST→GET→PUT) |
| `week-recipes-set` | `{"recipes":[…]}` | Create the week's recipes, all tagged `aktuell` |
| `promote` | `{"names":[…]}` / `{"slugs":[…]}` | Promote `aktuell` → `Speiseplan` (favourite) |
| `clear-week` | — | Delete all `aktuell` recipes |
| `shopping-set` | `{"list","mode","items":[{name,label}]}` | (Re)fill the shopping list with store labels |
| `mealplan-set` | `{"entries":[{date,entryType,recipe}]}` | Optional Mealie calendar entries |

Details and the Mealie API reference are in `meal-plan/mealie-api.md`.

## Repo layout

```
.
├── README.md
├── .gitignore                  # ignores mealie.json + __pycache__
└── meal-plan/                  # copy this into ~/.claude/skills/
    ├── SKILL.md                # the skill definition / instructions
    ├── mealie_api.py           # Mealie API helper (stdlib only)
    ├── mealie-api.md           # Mealie API reference notes
    ├── mealie.json.example     # credentials template → copy to mealie.json
    ├── pantry.md               # assumed-on-hand staples (edit for your kitchen)
    └── history.md              # meal history (starts empty, fills over time)
```

## Security

- **Never commit `mealie.json`** — it holds your API token and is gitignored.
- Everything committed here contains only placeholder values.
- Treat the long-lived token like a password; rotate it in Mealie if exposed.
