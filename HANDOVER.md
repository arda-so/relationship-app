# Handover Notes

## App Summary

Private two-person relationship web app for `J` and `A`.

Current goals:
- mobile-friendly shared app
- password-protected
- PostgreSQL-backed
- local-first on Arda's Mac
- reachable from phones through Tailscale
- avoid spreadsheet feel
- avoid spaghetti / duplicated frontend logic

## Current Runtime

App root: [relationship_app](/Users/solmaz/relationship_app)

Main files:
- [app.py](/Users/solmaz/relationship_app/app.py)
- [index.html](/Users/solmaz/relationship_app/index.html)
- [start_relationship_app.command](/Users/solmaz/relationship_app/start_relationship_app.command)
- [show_phone_link.command](/Users/solmaz/relationship_app/show_phone_link.command)

Current startup:

```bash
cd /Users/solmaz/relationship_app
REL_APP_HOST=0.0.0.0 REL_APP_PORT=8050 REL_APP_PASSWORD="Arda2035" python3 app.py
```

Current phone URL through Tailscale:

```text
http://100.74.152.24:8050
```

Important:
- Mac must stay on
- app process must stay running
- phone must have Tailscale connected
- PostgreSQL is local on the Mac
- password is currently `Arda2035`

## Start Here

Start with these files:
- [AGENT_NOTES.md](/Users/solmaz/relationship_app/AGENT_NOTES.md)
- [app.py](/Users/solmaz/relationship_app/app.py)
- [index.html](/Users/solmaz/relationship_app/index.html)
- [start_relationship_app.command](/Users/solmaz/relationship_app/start_relationship_app.command)
- [show_phone_link.command](/Users/solmaz/relationship_app/show_phone_link.command)

If touching deployment later:
- [requirements.txt](/Users/solmaz/relationship_app/requirements.txt)
- [render.yaml](/Users/solmaz/relationship_app/render.yaml)
- [DEPLOY.md](/Users/solmaz/relationship_app/DEPLOY.md)

## Architecture

Backend:
- Python
- built-in HTTP server
- PostgreSQL via `psycopg`
- CRUD-style JSON API
- one table per section/module
- schema bootstraps in `postgres_schema()`

Frontend:
- single-file app in [index.html](/Users/solmaz/relationship_app/index.html)
- inline CSS + JS
- state object per section
- shared CRUD/rendering patterns
- user explicitly asked to avoid spaghetti and duplication

PWA assets:
- [manifest.webmanifest](/Users/solmaz/relationship_app/manifest.webmanifest)
- [sw.js](/Users/solmaz/relationship_app/sw.js)
- [icon.svg](/Users/solmaz/relationship_app/icon.svg)

## Current Modules

Navigation/modules currently in the app:
- `Home`
- `Weekly`
- `Daily`
- `Gratitude`
- `Safe Drop`
- `Radar`
- `Intimacy`
- `Matcher`
- `Vault`
- `Dates`
- `Plans`

Backend section keys in [app.py](/Users/solmaz/relationship_app/app.py):
- `weekly`
- `daily`
- `gratitude`
- `safe_drop`
- `monthly_radar`
- `intimacy`
- `desire_matcher`
- `fantasy_vault`
- `dates`
- `future`

## Feature Notes

### Weekly
- separate J/A fields
- best part, hard part, appreciation, support, notes

### Daily
- free-form daily feedback
- J mood, A mood, shared tone
- reflections and shared pulse
- dashboard daily streak uses this data

### Gratitude
- simple positive feed
- `from_person`, `to_person`, `message`
- UI filters: `all` / `to J` / `to A`

### Safe Drop
- asynchronous hard-conversation inbox
- title, message, reply, status, replied_at
- UI upgraded to inbox/detail split
- status filtering exists

### Monthly Radar
- monthly scoring by person
- categories include communication / romance / intimacy / chores / finances / happiness
- notes field
- UI has summary/trend card

### Intimacy
- lighter shared intimacy notes section

### Desire Matcher
- overlap-focused yes/maybe/no/birthday style matching
- dashboard count computes matches from overlap
- UI has featured card, next/prev, match filter
- overlap computed client-side, not persisted as separate matches table

### Fantasy Vault
- recently added
- table: `fantasy_vault_entries`
- fields:
  - `created_by`
  - `title`
  - `theme`
  - `entry_text`
  - `inspiration_link`
- frontend section exists with save/edit/delete
- sidebar label is `Vault`

### Dates
- date idea bank

### Plans
- future/shared plans

## Frontend Patterns

Important reusable structures in [index.html](/Users/solmaz/relationship_app/index.html):
- `routes`
- `state`
- `forms`
- `feedFilters`
- `loadAll()`
- `renderDashboard()`
- `handleSubmit(...)`
- `renderFeed(...)`
- `beginEdit(...)`
- `deleteEntry(...)`

If adding a module, follow the same pattern:
1. section config in backend
2. Postgres table in schema
3. route entry in frontend
4. state array
5. form reference
6. nav button
7. section markup
8. render block
9. load in `loadAll()`
10. dashboard count if relevant
11. `handleSubmit(...)`

## Current UI State

- app was moved toward a SaaS-like style
- earlier mobile bug came from blur/fixed-nav compositing
- that was reduced by simplifying mobile rendering
- user reported duplicated/smeared panels during scroll; latest pass removed the riskiest mobile behavior
- if mobile rendering issues continue, simplify visual effects further before adding complexity

## Known Operational Issues

- ports were colliding often because multiple app instances were left running
- solution was to standardize on `8050`
- [start_relationship_app.command](/Users/solmaz/relationship_app/start_relationship_app.command) should always use:
  - `REL_APP_HOST=0.0.0.0`
  - `REL_APP_PORT=8050`
  - `REL_APP_PASSWORD=Arda2035`
- [show_phone_link.command](/Users/solmaz/relationship_app/show_phone_link.command) exists to print the phone URL

## Access / Hosting Notes

Current working model:
- private access through Tailscale

Not yet finished:
- stable public HTTPS hosting

Past exploration:
- Cloudflare quick tunnel worked but triggered trust/warning issues
- Android install behavior was poor on local/Tailscale/non-HTTPS contexts
- Render deployment files were prepared but not completed
- Tailscale is currently the best working private setup

## Deployment Preparedness

Repo is on GitHub:
- `arda-so/relationship-app`

Deployment support files already exist:
- [render.yaml](/Users/solmaz/relationship_app/render.yaml)
- [Procfile](/Users/solmaz/relationship_app/Procfile)
- [requirements.txt](/Users/solmaz/relationship_app/requirements.txt)
- [.env.example](/Users/solmaz/relationship_app/.env.example)
- [DEPLOY.md](/Users/solmaz/relationship_app/DEPLOY.md)

Current production reality:
- not publicly deployed
- not on stable HTTPS domain
- mobile `install app` behavior will stay limited until HTTPS hosting is real

## What The User Cares About

- mobile-first feel
- clean design
- app-like, not spreadsheet-like
- no spaghetti code
- no duplicate rendering/data models
- practical emotional usefulness over overengineering
- privacy
- shared use by two people

## Suggested Next Steps

Best next modules:
- `Repair Log`
- `Media Queue`

Best next platform improvement:
- stable HTTPS hosting

Best next UX improvement:
- further simplify mobile layout if any rendering bugs remain
- then improve charts/history views

## Verification

After backend edits:

```bash
python3 -m py_compile /Users/solmaz/relationship_app/app.py
```

## Quick Start For Next Agent

1. Open [app.py](/Users/solmaz/relationship_app/app.py)
2. Open [index.html](/Users/solmaz/relationship_app/index.html)
3. Start app on fixed port `8050`
4. Check Tailscale phone flow
5. Preserve existing section patterns
6. Do not introduce a second frontend architecture
