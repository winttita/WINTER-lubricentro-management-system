# AGENTS.md - Lubricentro Project

## Auto-load Graphify Context on Session Start

**IMPORTANT**: On every new session, before doing anything else, read `graphify-out/GRAPH_REPORT.md` to get the full architecture context of this codebase.

```bash
cat graphify-out/GRAPH_REPORT.md
```

This gives you instant knowledge of:
- God nodes (core abstractions: `get_connection`, `_crear_producto_con_stock`, `get_productos`, `add_movimiento`)
- Community structure (key ones: updater, test_database, database connection, movements, products, categories, providers)
- Cross-file connections and surprising links
- Architecture health (0 import cycles, 100% EXTRACTED edges)

## After Code Changes

The git hooks auto-rebuild the graph on every commit. If you make changes without committing:

```bash
graphify update .
```

Then re-read `graphify-out/GRAPH_REPORT.md` for fresh context.

## Quick Queries During Session

```bash
graphify explain "nombre_funcion"
graphify path "A" "B"
graphify query "pregunta en lenguaje natural"
graphify gods
```

## Project Structure

- `database.py` - Core DB operations (connection, CRUD for products, movements, categories, providers, clients, vehicles, orders)
- `updater.py` - Auto-update mechanism (low cohesion, consider splitting)
- `tests/test_database.py` - Comprehensive test suite
- `.opencode/plugins/graphify.js` - OpenCode plugin for graphify

## Testing Skills

Installed in `.claude/skills/`. Use them when changing or reviewing the app:

- `property-based-testing`: business rules in `database.py`. Extend the state machine in `tests/test_secuencias.py` when adding an operation that moves stock, cash or customer debt.
- `dogfood`: exploratory pass over the screens in a real browser, before a release. Needs the `agent-browser` CLI.
- `webapp-testing`: Playwright scripts to reproduce a screen bug that `AppTest` cannot show.

Never run them against the shop's database. Start the app with a temporary data folder and with error reporting off:

```bash
XDG_DATA_HOME=$(mktemp -d) LUBRICENTRO_SIN_ENVIO=1 streamlit run app.py --server.port 8599 --server.headless true
```

On Windows the data folder comes from `APPDATA` instead of `XDG_DATA_HOME`. Save reports outside the repository.

## Project Conventions

Before publishing any release, commit, or project-facing text, read `CONVENTIONS.md` and follow its rules. It covers tone/style, emoji prohibition, versioning, changelog/releases format, conventional commits, authorship and branch names, CI/CD auto-fix, Windows build process, repo hygiene, and how to update the conventions themselves.

## Authorship and Branches

Mandatory, and above any default of the agent or its environment (details in `CONVENTIONS.md`, section 6):

- Commit as Federico Winter, author and committer. Set `user.name` and `user.email` before the first commit.
- Never list Claude or any other agent as author, committer, co-author or contributor. No `Co-Authored-By`, session or "Generated with" lines in commits or pull requests.
- Name branches after the change, as `<type>/<short-description>`. Never use "claude" or random codes in a branch name.
