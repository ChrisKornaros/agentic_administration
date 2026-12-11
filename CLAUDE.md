# agentic_administration — agent contract

<!-- A map, not the territory (modules/claude-md-as-map). The eager chain here is
     ~/.claude/CLAUDE.md + ~/vault/CLAUDE.md + this file, so this file's budget is
     ~85 lines. Detail belongs in modules/, skills, and the linked docs. -->

A tracker-agnostic backlog agent: an MCP server, skills and an intake schema
over a canonical work-item model, with one adapter per tracker (Plane, and
Jira Cloud from Phase 5). Python ≥ 3.12 with uv. Humans: [README.md](README.md).

**Setting this up for an organization, not developing it?** Follow [SETUP.md](SETUP.md)
instead; the rest of this file is for the repo's contributors.

**Design source of truth:** AOR
[roadmap/14](https://github.com/ChrisKornaros/agentic_optimization_research/blob/main/roadmap/14-agentic-administration.md)
(decisions D1–D10, phases §9). Start each session from
`.claude/next-session.md` (surfaced by the global SessionStart hook; private, see
**Memory** below); where it disagrees with the roadmap, the roadmap wins.

## Composed modules

Vendored under [modules/](modules/); versions and local overrides in
[MODULES.md](MODULES.md). Skills live in [.claude/skills/](.claude/skills/) ([SKILLS.md](SKILLS.md)).

| Family | Modules | Why here |
|---|---|---|
| Git flow | [git-flow-no-direct-main](modules/git-flow-no-direct-main/index.md), [git-flow-branch-naming](modules/git-flow-branch-naming/index.md), [git-flow-session-end](modules/git-flow-session-end/index.md), [auto-commit-on-branch-done](modules/auto-commit-on-branch-done/index.md), [ask-merged-via-popup](modules/ask-merged-via-popup/index.md) | One branch = one PR; Chris merges in the GitHub UI |
| Sessions | [session-handoff](modules/session-handoff/index.md), [phase-kickoff](modules/phase-kickoff/index.md) | A phased build spanning many sessions |
| Verify | [smoke-before-commit](modules/smoke-before-commit/index.md), [verifiable-goal-before-code](modules/verifiable-goal-before-code/index.md) | `uv run pytest` gates every commit; name the check before coding |
| Integration | [secrets-no-plaintext](modules/secrets-no-plaintext/index.md), [external-api-adapter-boundary](modules/external-api-adapter-boundary/index.md), [no-live-external-in-tests](modules/no-live-external-in-tests/index.md) | The product *is* a token-authenticated adapter layer over tracker APIs |
| Scope | [stay-in-project-tree](modules/stay-in-project-tree/index.md), [no-sudo-as-shortcut](modules/no-sudo-as-shortcut/index.md) | Shell access; the denies live in `.claude/settings.json` |
| Toolchain | [python-uv-only](modules/python-uv-only/index.md), [no-cat-head-via-bash](modules/no-cat-head-via-bash/index.md) | uv for everything; Read, not `cat` |
| Docs | [claude-md-as-map](modules/claude-md-as-map/index.md), [docs-two-layer](modules/docs-two-layer/index.md), [status-emoji-discipline](modules/status-emoji-discipline/index.md) | README for humans, this file for agents; 🟢🟡🔴 flips ride the feature PR |
| Coding | [assumptions-before-code](modules/assumptions-before-code/index.md), [minimum-code-first](modules/minimum-code-first/index.md), [surgical-diffs-only](modules/surgical-diffs-only/index.md) | Per-edit discipline (experimental) |
| Preflight / review | [substrate-preflight](modules/substrate-preflight/index.md), [tight-code-review](modules/tight-code-review/index.md) | `/substrate-preflight` for new vendor surfaces (`mcp` SDK, Jira); `/tight-review` before merge |

## Session shape

Canonical loop: [git-flow-session-end](modules/git-flow-session-end/index.md), run via
`/session-wrapup`. When the branch goal is met and verified, in one response:

1. **Doc sync + hand-off, before committing:** README status/layout,
   [conformance/README.md](conformance/README.md) after a live run and this file, all in
   the same diff; overwrite `.claude/next-session.md` from roadmap/14, which stays out of the PR.
2. **Commit → push → `gh pr create`** with the
   [Delivered + Verified](https://github.com/ChrisKornaros/agentic_optimization_research/blob/main/templates/_shared/git-workflow.md#the-delivered--verified-footer)
   footer. No "ready to commit?" stall.
3. **Merge popup** via `AskUserQuestion`: Merged · Not yet · Changes requested.
4. **Verify** `gh pr view <N> --json state,mergedAt` before any cleanup; re-pop unless `MERGED`.
5. **Clean up:** `git switch main && git pull --ff-only && git branch -d <branch> && git fetch --prune`.
6. **Memory triage:** project state → the memory store below; transferable lessons → flag for an AOR session.
7. **Print the fixed-format Session end block** (module step 6), with no guessed next step.

Per task: write "done when `<command>` shows `<result>`" before coding.

## Project rules

- **Verify:** `uv sync`, then `uv run pytest`, which is offline and the smoke for every commit; CI
  ([.github/workflows/test.yml](.github/workflows/test.yml)) runs it with `uv sync --locked` on every push and PR. Live
  surfaces are [probes/](probes/) (read-only) and [conformance/](conformance/) (writes); run them
  only when the task calls for it. Live conformance asks permission.
- **No delete path, anywhere.** Work is completed or cancelled; no adapter method, server
  tool, probe or conformance case may delete. The one DELETE on any wire is ClickUp taking a tag off a
  task, which has no other verb (Chris, 2026-11-23): its transport refuses every other.
- **Read-proven before write.** Adapter writes refuse until `describe_board` is clean; prove new
  vendor behavior with a read first; writes go only to the throwaway boards (Plane `AGADMIN`, Jira `AGADM`),
  the throwaway Confluence space `AGKB` (Phase 6b) and, for ClickUp, a throwaway Space that Chris names and
  runs the suite in himself (roadmap/14 D51); never a team's real board or Space.
- **Secrets** resolve only via [server/secrets.py](server/secrets.py) (the env var named by
  `token_env`, or its Bitwarden item). Never print a token or `BW_SESSION`. Live runs: Chris writes
  `umask 077; bw unlock --raw > ~/.cache/bw_session`; then Plane is
  `PLANE_API_KEY_BW_ITEM=<the Plane item's id> PLANE_API_KEY_BW_FIELD=API BW_SESSION="$(cat ~/.cache/bw_session)"`,
  with the id from project memory (`plane-bitwarden-item`). The name `Plane` works too, since an
  ambiguous name now resolves to the exact match. AOR's `tools/plane/.env` no longer carries the field (2026-09-27). Jira: both `JIRA_API_TOKEN_BW_ITEM` and
  `JIRA_USER_BW_ITEM` name its one item (the email is its username: `JIRA_USER_BW_FIELD=username`).
  Confluence reuses that token on the same site, under `/wiki` (D29).
- **Board content never lands in git:** `boards/`, `probes/probe-report.json`,
  `conformance/reports/` and `transcripts/raw/` are gitignored; only `*.example` files and
  summarized `transcripts/*.md` (keys and checks, no item text) are committed.
  [tests/test_public.py](tests/test_public.py) fails on a tracked one, a token-shaped string, a
  random (v4) UUID or a real `*.atlassian.net` site; the fakes' ids are made up, never v4.
- **Live requester runs** load this repo as a plugin from an empty directory: Chris runs
  `claude --plugin-dir <repo>` with `AGENTIC_ADMIN_BOARD` + the token env exported (plus
  `AGENTIC_ADMIN_KNOWLEDGE` for the docs) and the framing `--append-system-prompt` (exact block:
  README → Hosts → Claude Code). Chris plays the requester;
  afterwards read the session JSONL under `~/.claude/projects/<cwd-key>/` and check the board read-only.
  **Through Hermes** (ms01, Docker): the `po` profile ([examples/hermes/](examples/hermes/) with ms01's
  paths, `knowledge` included; its `.env` holds the Plane key, the bot token and the Jira token + email),
  in the bot's Discord channel. Afterwards read the
  session from `~/.hermes/profiles/po/state.db` (open it `mode=ro`), and read the board back with `get_item`
  run inside the container (`docker exec --user hermes`, po's venv and `.env`).
  **Through the Agent SDK:** `uv run --group agent-sdk python examples/agent-sdk/chat.py` from the repo
  (it makes its own empty working directory), with the board env plus a metered `ANTHROPIC_API_KEY`
  or `ANTHROPIC_API_KEY_BW_ITEM`, never a claude.ai login. The transcript is `<session id>.jsonl`
  under `~/.claude/projects/`, with the id printed at start. Offline, point `ANTHROPIC_BASE_URL` at a
  local stub to capture the exact request (model, tools, system prompt) without spending anything.
- **Dependencies:** one runtime dependency, the official `mcp` SDK, pinned `>=2.2,<3` (v2: `MCPServer`,
  not `FastMCP`). The model, config, intake schema and adapters stay stdlib-only. Every new runtime dependency
  needs its reason in the PR plus a `/substrate-preflight`. `claude-agent-sdk` (`>=0.2.160,<0.3`) is
  not one: it is the optional `agent-sdk` dependency group, for the example alone. Nor is `microsoft-teams-apps`
  (`>=2.2.1,<3`): the optional `teams` group, for `examples/teams/bot.py`, installed in CI so its tests run.
  Nor is the `otel` group (the OpenTelemetry SDK and OTLP exporter): telemetry is a host's choice and off by
  default (README → Telemetry); the group holds no instrumentation package, and [tests/test_telemetry.py](tests/test_telemetry.py) holds both.
- **Layering:** adapters stay mechanical ([adapters/base.py](adapters/base.py)). Conventions (the review
  label, `external_id` = `intake_id[/part]`, propose → commit with a 30-minute token (the draft is also a JSON file under `AGENTIC_ADMIN_DRAFTS`, by default the user's cache, so it outlasts a server restart; empty keeps it in memory), title-case
  warnings, the template fill) live in [server/service.py](server/service.py); [server/mcp_app.py](server/mcp_app.py) only
  registers the 11 tools. The SDK runs sync tools in threads, so the service serializes adapter calls.
  One server serves many boards (D43, inferred, for AOR): `Boards` holds a `BoardService` per board, named by
  its file stem, and every tool takes `board` (optional with one). With several, `describe_board()` lists them
  from the configs, any other call without one refuses, and a token never commits on another board. The
  skills ask which board unless the request names it (Chris, 2026-10-09).
  Open issues are a third server, one read tool behind `IssueSource`: [issues/](issues/) (AOR roadmap/20 D9–D13).
  Its second source is Azure DevOps (`issues/azure_devops.py`), where the open items are active pull requests;
  it is written from Microsoft's reference and has read no live organization.
  The docs are a second server (D27), never board tools: [knowledge/mcp_app.py](knowledge/mcp_app.py)
  registers `search_docs` / `get_doc` over [knowledge/docs.py](knowledge/docs.py), same pattern.
- **Releases:** one PR bumps `pyproject.toml` and `.claude-plugin/plugin.json`, re-runs `uv lock`, and adds
  the CHANGELOG entry and the README's status line; [tests/test_release.py](tests/test_release.py) fails on any
  mismatch, and both servers report the installed version. After the merge, Chris approves the `v<version>` tag
  and the GitHub release, made from that CHANGELOG entry. No PyPI.
- **Public (D9):** MIT, public since 2026-10-27 (v0.1.0). No company names or company data in code,
  docs, fixtures, commits, PR bodies or comments: each is public the moment it lands.
- **Git:** `main` only; `feat/phase<N>-<slug>` (one PR per phase step), `chore/<slug>`,
  `docs/<slug>`. AOR changes are separate PRs in AOR.
- **Memory:** `~/vault/claude/memory/agentic_administration/`, symlinked per machine from
  `~/.claude/projects/<key>/memory`. The vault's hooks commit it; never commit it from here.
  The hand-off lives there too, as `next-session.md`, since the repo is public; `.claude/next-session.md`
  is a gitignored symlink to it, made once per machine:
  `ln -s ../../../claude/memory/agentic_administration/next-session.md .claude/next-session.md`.
- **`plane-board-ops`** drives AOR's `tools/plane/plane.py`, not this repo's adapter.

## Layout

| Path | Role |
|---|---|
| [server/](server/) | Canonical model, board config, secrets; the MCP server (`python -m server <board.toml or boards/>`, stdio; a directory serves each `*.toml` with a `backend`, and skips the rest, such as docs configs) |
| [schema/](schema/) | The intake record (one request → its parts) and its Markdown rendering; `propose_item(intake=…, part=…)` consumes it |
| [skills/](skills/) | The **product** skills (public): `intake` (its context step also calls `search_docs` → `get_doc` where the host has them), `create-story` / `create-bug` / `create-epic`, `plan-sprint` (rollover: one yes, then close → create → move), `plan-cycle` (a cycle from the templates' `days` cadence: one yes on the exact write-up, then cycle → epic → each slot under it → read-back; ids `<first day>-cycle/<template>-<date>`, so a rerun finds what landed; intake sends a dated piece there), `draft-caption` (a description that is a post's caption, checked against the board's `[caption]` rules from `describe_board`, which the server reports and never enforces; one yes, then one `update_item` of the description alone and a read-back, or the text handed to plan-cycle for a slot; null rules, no draft), `bulk-update` (one change to a set of existing items: filtered reads, never the whole board; one yes on each item's value now and after, then one `update_item` per item and one more read; membership judged by `find_items(iteration=…)` alone), `groom` (the review queue via `find_items(label=…)`; its step 3, and only it, reads the team's rules via `search_docs` → `get_doc`, one link deep, and a page never adds a write; one yes, then a fresh `get_item` before each `update_item`). Not the dev skills in `.claude/skills/`. Frontmatter is `name` + `description` only, and tools are named bare because hosts prefix them. [tests/test_skills.py](tests/test_skills.py) ties them to the 11 + 2 tools, the tools' arguments and the schema |
| [adapters/](adapters/) | `base.py` interface + error taxonomy; `plane/` and `jira/` adapters (`jira/adf.py`: Markdown ↔ ADF, tables included, shared with Confluence); `clickup/` (one Space is the board, and every task read or written is checked against it; a new item goes into `connection.list` or its parent's List, the key is the text custom field `connection.xid_field`, a sprint is found and joined but never made or closed; the writes passed live conformance on a throwaway Space on 2026-11-24; [tests/test_clickup_adapter.py](tests/test_clickup_adapter.py) on `fake_clickup.py`); [README.md](adapters/README.md), the guide to writing one, tied to `base.py` and the wiring by [tests/test_adapter_guide.py](tests/test_adapter_guide.py), which also scans every adapter for a DELETE |
| [knowledge/](knowledge/) | Phase 6b, stdlib only: `python -m knowledge publish <dir> --config <toml>`, a dry run unless `--apply`. It publishes Markdown → Confluence pages over the Jira transport (`confluence.py` is the only file that knows the wire), an Obsidian vault's graph included: relative links and `[[wikilinks]]` become page links, front matter a table, and each page ends with its backlinks and finds its pages by the `md-source` property, both under the configured parent and by CQL label, since the search index lags; a page counts only if it carries the label (one label per tree; trees may share a parent). No DELETE: the classic token can delete (D29), so [tests/test_knowledge.py](tests/test_knowledge.py) scans for one. `python -m knowledge serve --config <toml>` is the `knowledge` MCP server (step 4, [tests/test_docs.py](tests/test_docs.py)): the same TOML, scoped to its space + label, CQL `siteSearch` (ranked; `text ~` isn't), `get_doc` refusing any page outside that scope; an empty `--config` serves no tools |
| [SETUP.md](SETUP.md) | The setup in order, for an agent given the repo's URL or a person: the questions, the config, the `describe` loop, the token, the host, the first write. It points to the README for reference, never restates it, and its agent rules keep tokens and board writes out of setup. [tests/test_setup.py](tests/test_setup.py) ties its links, commands and token variables to the code |
| [CHANGELOG.md](CHANGELOG.md) | Every release, newest first ([Keep a Changelog](https://keepachangelog.com/en/1.1.0/)): what it added, what hasn't run live, the known issues |
| [.github/workflows/](.github/workflows/) | `test.yml`: CI, the offline suite on every push to `main` and every PR. `examples/knowledge/publish-docs.yml` is an example for a docs repo, not this repo's CI |
| [.claude-plugin/](.claude-plugin/) | `plugin.json`: `skills/` + two servers as a Claude Code plugin: `board` (from `AGENTIC_ADMIN_BOARD`) and `knowledge` (from `${AGENTIC_ADMIN_KNOWLEDGE:-}`; the `:-` matters, since an unset variable fails a plugin server, and empty means no tools). Inline `mcpServers`, not a root `.mcp.json`, which would also load in dev sessions |
| [conformance/](conformance/) | Live adapter suite + dated results; `knowledge.py` is the publisher's live suite (`python -m conformance.knowledge <kb.toml>`: a fresh, empty parent page per run id, one stop for a person to archive the orphan) |
| [probes/](probes/) | Dated read-only API evidence |
| [transcripts/](transcripts/) | Dated summaries of live gate sessions (Phases 3, 4, 6 and 6c, the 6b read gate, the Hermes docs run, the first real-board run on Food Content, the groom graph run, and the setup self-test) |
| [tests/](tests/) | Offline unit tests (`fake_plane.py`, `fake_jira.py`, `fake_confluence.py` transports) |
| [examples/boards/](examples/boards/) | The committed board-config templates (Plane, Jira, and a calendar board). `board_type` (D38): a `calendar` board may leave `bug` out (capabilities report it `absent`) and has review off unless it names `labels.review` (D39, D40). `[fields]` (D41) maps a name to a Plane work-item property or a Jira `customfield_*` (on Jira, only once it is on a screen); items carry `start_date` / `target_date` (Jira: "Start date" by name, `duedate`). `[templates.<name>]` (D41, D42): level, feature, labels, fields, state, a `{month}` `{year}` title pattern, a skeleton whose `{description}` takes the request's text, and the `days` + `dates` cadence, used by `propose_item(template=…)`; [tests/test_config.py](tests/test_config.py) loads every example |
| [examples/knowledge/](examples/knowledge/) | The publisher's config template (site, space, parent page, label, write cap); the real one goes in gitignored `boards/`. `publish-docs.yml`: the publish-on-push GitHub Actions job, tied to the CLI and the template by [tests/test_knowledge.py](tests/test_knowledge.py) |
| [examples/hermes/](examples/hermes/) | Hermes reference wiring: a profile `config.fragment.yaml` (stdio servers: `board` over `boards/` with every backend's token and the 11-tool include, so one profile serves every board; an optional `knowledge` with the 2; skills in place, `write_approval`) + `SOUL.md` (the framing line). [tests/test_examples.py](tests/test_examples.py) ties both to the tools and the README |
| [examples/teams/](examples/teams/) | The Teams bot, run in Agents Playground (2026-11-24) and not yet in a tenant; there it sends `markdown`, since the Playground refuses `extendedmarkdown`. The bridge asks for each write in words (`WRITE_LEADS`, one per write tool), and `AGENTIC_ADMIN_INSTRUCTIONS` adds a team's own rules after the framing line. `bot.py` is the Teams side, on `microsoft-teams-apps` (the optional `teams` group): direct chats only; the handler starts `Bridge.handle` as a task and returns, since Teams waits 25 s; "Working on it…" is posted when a turn starts and edited into the agent's first words; `TEAMS_OWNER` / `TEAMS_ALLOWED` are Entra object ids, and `--playground` (unsigned requests) binds 127.0.0.1 and refuses a `CLIENT_ID`. [tests/test_teams_bot.py](tests/test_teams_bot.py) posts fake activities to the real SDK's route and catches its replies with a client middleware; it skips without the group, and CI installs it. `bridge.py`, standard library only: one agent session per conversation in a JSON file, turns in order, `/new`, a redelivery dropped, and a yes from the sender before each write. `billing()` reads the environment: a metered credential serves the owner and the allow-list, a Claude plan login serves **the owner alone** (a plan seat is one person's). `agent.py` is its Agent SDK side, a turn at a time (`session_id`, then `resume`), forcing no credential; `terminal.py` drives it with no chat platform. [tests/test_teams_bridge.py](tests/test_teams_bridge.py) runs the bridge against a fake agent and ties `agent.py` to `chat.py`'s constants by AST |
| [examples/agent-sdk/](examples/agent-sdk/) | The Agent SDK terminal chat (`chat.py`): the repo as a plugin, the framing line, `tools=["Skill"]` + the 11 board tools and the 2 docs tools only, no settings sources or claude.ai connectors, reads unasked and each write behind a `y`. [tests/test_examples.py](tests/test_examples.py) reads its constants by AST (the SDK is optional) and ties them to the servers' read-only annotations, SOUL.md and the README's `--allowedTools` (`${T}` board, `${K}` docs) |
