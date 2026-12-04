# Haelion – 2.5D MMORPG (repo: 2dmmo)

Read first: `docs/GAME_PLAN.md` (decisions D-xx are binding), `PROJECT_STATE.md` (backlog + status).

## Project
- Client: Godot 4.x, GDScript. Backend: Python 3.12. Assets: Blender 4.5 + Python → GLB.
- DB: SQLite now, PostgreSQL later. Server runs in Docker (`docker compose up`).
- True 3D, fixed isometric 3/4 camera, stylized hand-painted look (Torchlight/WoW-like).
- Dedicated, server-authoritative multiplayer. WebSocket + JSON, 20 Hz tick.
- Code, identifiers, UI text: English. Docs (`docs/**`, `PROJECT_STATE.md`): Hungarian.

## Session ownership
| Session | Owns (only these may be written) |
|---|---|
| A (Claude Code desktop) | `server/`, `shared/` (incl. `shared/data/tips.json`), `docs/PROTOCOL.md`, `docker-compose.yml`, root `CLAUDE.md`, `docs/GAME_PLAN.md`, `tools/audio/`, `client/assets/audio/` (generated audio + `manifest.json`), (`tools/worldgen/`, `shared/world/`, `client/world/terrain/` handed to B on 2026-12-04) |
| B (Visual Studio) | `client/` (except A's audio folder; incl. `client/shaders/`, `client/world/terrain/`), `tools/worldgen/`, `shared/world/`, `tools/blender/`, `docs/ART_GUIDE.md`, `docs/ART_UPGRADE_GUIDE.md` |
| Both | `PROJECT_STATE.md` – each edits only its own section |

- Never modify files owned by the other session.
- `shared/` (game data JSON) and `docs/PROTOCOL.md` are owned by A. B requests changes in `PROJECT_STATE.md` → "Requests". A interface change is announced there before it lands.
- Tasks: only items in the `PROJECT_STATE.md` backlog of your column count as assigned; take them in order. Do not start unassigned work.

## Git workflow
- A works in `jatek2` on `main`. B works in worktree `jatek2-client` on branch `client`.
- Sessions commit and push themselves (user decision). One commit per finished task, prefix `server:` / `client:` / `art:` / `docs:`.
- A: `git pull --rebase origin main` → `git push origin main`.
- B: `git fetch origin && git rebase origin/main` → `git push origin client:main` (and `git push origin client`).
- Never force-push `main`. Never commit secrets, `.env`, DB files, Blender caches.

## Agent hierarchy
- OPUS: architecture, complex debugging, critical reviews.
- SONNET: main implementation. HAIKU: repetitive, isolated, mechanical subtasks.
- Use the cheapest capable model. Spawn subagents only when they add clear value. Continue an existing agent (SendMessage) rather than spawning a new one for the same area.

## Token optimization – strict
- Be extremely concise. Never repeat existing context or documentation.
- Read only relevant files, in targeted slices. Targeted searches, no full-repo scans.
- No large file/log dumps into context; filter output to failures.
- Never explain obvious operations. No unnecessary documentation. No unrelated refactoring.
- Do not repeat successful tests without reason.
- Reuse existing code, utilities and architecture. Smallest correct solution.
- Do not speculate when repository evidence is available.

## Development rules
- Inspect existing code before editing. Preserve established interfaces.
- No new dependency without a one-line justification (in the commit message).
- Modular and data-driven: items, mobs, abilities, quests, classes live in `shared/data/*.json`, not in code.
- Server is authoritative for all gameplay calculations. Never trust client-reported damage, inventory, XP, currency, loot, position beyond validated input.
- No TODO/FIXME in code, no commented-out code — put follow-ups into `PROJECT_STATE.md`.

## Testing
- Test meaningful changes; run only relevant tests (server: `pytest server/tests -q -k <name>`).
- Never claim tests passed without execution. Report failures accurately.

## Task completion report
Return ONLY: 1) what changed, 2) files modified, 3) tests and results, 4) remaining blockers. Then update your section of `PROJECT_STATE.md`. Do not continue beyond the assigned task.
