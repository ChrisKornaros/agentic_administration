# agentic_administration

Turn a request typed into a chat window into a well-formed backlog item:
an epic, story, bug or task, with acceptance criteria, filed under the
right parent and in the right sprint, on the tracker your team already
runs. Plane and Jira Cloud are supported; another tracker is one adapter.
ClickUp is the newest: its adapter has passed the live conformance suite
on one throwaway Space.

> **Status: 0.1.0, the first release** ([the changelog](CHANGELOG.md)).
> Everything below runs and has been proven against live trackers
> ([the evidence](#evidence)), which also lists what hasn't run live yet.
> Until 1.0, a minor release may change the board config or the tools.

**Setting it up for a team?** [SETUP.md](SETUP.md) is the whole setup in
order: what to ask, the config, the host and the first item. It is written
for a coding agent to follow, so you can give one this repo's URL and say
"set this up for my organization", or follow it yourself.

## What it is

- **An MCP server** with eleven tools over one model of work items:
  `describe_board`, `find_items`, `get_item`, `get_iteration`,
  `propose_item`, `commit_item`, `update_item`, `add_comment`,
  `create_iteration`, `close_iteration` and `move_to_iteration`. Any
  MCP-capable agent host can use it. This repo wires up three: Claude
  Code, the Claude Agent SDK and Hermes.
- **Skills** that carry the judgment, as plain `SKILL.md` files: an
  intake conversation for a non-technical request, filing a story, bug or
  epic with Given/When/Then acceptance criteria, sprint rollover,
  planning a calendar's month from templates, drafting a post's caption
  to the board's rules, and the product owner's review pass.
- **One config file per board.** Pointing the agent at your board means
  writing a TOML file: the backend, the connection, and how your
  tracker's types, states and labels map onto the model. No code changes.
  The token stays in the environment or your secret store, never in the
  file.
- **Propose, then confirm.** The agent drafts in chat, the requester says
  yes, and the item lands in the backlog with a review label for the
  product owner. There is **no delete path** anywhere: work is completed
  or cancelled, never removed.
- **Optional docs.** A publisher puts a folder of Markdown on Confluence,
  and a second MCP server lets the agent search it before filing a
  duplicate.

From the requester's side, it goes like this (an illustration, not a
transcript):

> **Requester:** Exporting the monthly report times out when I pick a whole year.<br>
> **Agent:** *asks what should happen instead, finds nothing related on
> the board, and shows a drafted bug: its title, its Given/When/Then
> criteria and where it will go.* File it?<br>
> **Requester:** Yes.<br>
> **Agent:** Filed WEB-142 in the backlog, labelled `needs-review` for the
> product owner.

The chat front end is not the product. It is whatever agent host you
already run, in Discord, Slack, a terminal or an IDE.

## Quick start

You need Python 3.12 or later, [uv](https://docs.astral.sh/uv/), and a
Plane project, on Plane Cloud or self-hosted, with an API key. For Jira,
see [Jira Cloud](#jira-cloud).

```sh
git clone https://github.com/ChrisKornaros/agentic_administration.git
cd agentic_administration
uv sync                # the server and the dev tools, into .venv
uv run pytest          # offline: no tracker or token needed
mkdir -p boards        # your real board configs live here; git ignores it
cp examples/boards/plane.example.toml boards/web-app.toml
```

Edit `boards/web-app.toml` to match your board ([the board
config](#the-board-config)), then check it against the board:

```sh
export PLANE_API_KEY=...   # the variable your config's token_env names
uv run python -m adapters.plane describe boards/web-app.toml
```

`describe` checks the file first and lists every problem in it before it
touches the network. Then it reads the board, which is a read, never a
write. It prints the board's types, states, labels, members, modules and
cycles as JSON, and lists every place the config doesn't fit the board.
Fix those until it ends with `config fits the board.` Until then, the
server refuses every write.

Then load it into a host: [Claude Code](#claude-code), [Hermes](#hermes)
or [your own code](#the-claude-agent-sdk).

## The board config

One TOML file per board, kept in `boards/`. Start from a template in
[examples/boards/](examples/boards/); their comments explain every key.

- [plane.example.toml](examples/boards/plane.example.toml): a Plane project for software work.
- [jira.example.toml](examples/boards/jira.example.toml): a company-managed Jira Scrum project.
- [calendar.example.toml](examples/boards/calendar.example.toml): a calendar
  board on Plane, such as a content calendar, with custom fields and
  templates.

| Key | Required | What it holds |
|---|---|---|
| `backend` | yes | `plane`, `jira` or `clickup` ([ClickUp](#clickup)) |
| `board_type` | no | `software` (the default) or `calendar` ([calendar boards](#calendar-boards)) |
| `confirm` | no | `always` (the default): the create skills ask before each create. `never`: they commit without pausing. `plan-sprint`, `plan-cycle` and `groom` wait for a yes either way |
| `description` | no | One line on what the board holds, shown when one server serves [several boards](#several-boards) |
| `[connection]` | yes | How to reach the board ([below](#connection)) |
| `[levels]` | yes | How each level of the model exists on the board ([below](#levels)) |
| `[states]` | yes | Each of the five canonical states, `backlog`, `todo`, `in_progress`, `done` and `cancelled`, mapped to a state name in your workflow. New items land in `backlog`; dropped work goes to `cancelled`. On Plane, any state can be mapped, whatever its group |
| `[labels]` | `review`, on a software board | `review`: the label every new item carries until the product owner signs it off. `taxonomy`: the board's other labels, such as `["frontend", "backend"]`, which `describe_board` lists for the agent; the review label needn't be repeated there. On Plane, each must already exist on the board; Jira makes a label the first time an item carries it |
| `[naming]` | no | `iteration`: the pattern sprint or cycle names follow, built from `YYYY`, `MM` and `DD`; other characters, such as `-`, are kept as written. The default is `"YYYYMM"`, as in `202611`. With `YYYYMM`, `plan-sprint` works out the next month itself; with any other pattern, it asks the PM for the next iteration's name and dates. `item_case`: `title`, `sentence` or `any` (the default). A title in the wrong case gets a warning and a suggested fix |
| `[fields]` | no | Custom fields ([below](#dates-and-custom-fields)) |
| `[templates.<name>]` | no | Item templates ([below](#templates)) |
| `[caption]` | no | The rules a description meets when it is a caption ([below](#caption-rules)) |

The file is checked when it loads, and every problem is listed at once.

### Connection

`token_env` is the *name* of the environment variable that holds the API
token, never the token itself; a value that looks like a token fails to
load. Instead of the variable, `<token_env>_BW_ITEM` may name a Bitwarden
item, by id or name, with `BW_SESSION` set (`<token_env>_BW_FIELD` picks
a custom field). Secrets resolve only through
[server/secrets.py](server/secrets.py).

| Backend | Keys |
|---|---|
| `plane` | `token_env`; `workspace`, the workspace slug in your Plane URL; `project`, the project's id, its identifier (such as `WEB`) or its name; `base_url` only for a self-hosted Plane: its API root, `https://<your Plane host>/api/v1` (Plane Cloud's is the default) |
| `jira` | `token_env` and `user_env`, the variables holding a classic API token and the account's email; `site`, such as `https://example.atlassian.net`; `project_key`; `board_id`, the Scrum board whose sprints are the iterations |
| `clickup` | `token_env`, the variable holding a personal token; `workspace`, the workspace's id; `space`, the id of the one Space that is the board; `list`, the List a new item is filed in, by name or id; `xid_field`, the text custom field that holds an item's idempotency key, by name or id; `sprint_folder`, optional: the Folder whose Lists are the sprints, by name or id |

### Levels

The model has six levels: Initiative > Epic > Feature > Story / Bug >
Task. Epic, Story, Bug and Task are the core: each is a real item on the
board. Initiative and Feature are optional. A board may collapse each
into a label, a component or a line in the description, so nothing the
requester said is lost. Sprints and cycles are iterations, a separate
axis; so is a grouping such as a component or a module.

Each level in `[levels]` takes exactly one form:

| Form | The level is | Typical use |
|---|---|---|
| `{ type = "Story" }` | a native work-item or issue type, by name or id | Plane work-item types; Jira issue types |
| `{ container = "module" }` | membership in a Plane module | Feature on Plane |
| `{ parent = "epic" }` | an item linked to its parent and marked by this label | a tracker or plan without types (not yet run live) |
| `{ label = "epic" }` | an item marked by this label alone | the same |
| `{ collapse = "label", template = "feature:{name}" }` | no item, but a label (`"label"`), a component (`"component"`) or a description line (`"description_line"`) on the items under it | Initiative and Feature only |

A software board maps all six levels; a calendar board may leave `bug`
out. In a collapse template, `{name}` is the name the request gave, so
`"**Initiative:** {name}"` writes `**Initiative:** Holiday sale` into the
description, and `{level}` is the level's name (`{id}` and `{key}` work
too, for a reference that has them). A label a collapse makes must exist
on the board.

On Plane, work-item types are a feature of the paid plans, and every
live run so far has used them. Without types, map the levels with
`parent` or `label`; neither form has run against a live board yet. A new Plane project has no Bug type, so add one (or
leave `bug` out of a calendar board).

### Calendar boards

`board_type = "calendar"` suits work planned by date a cycle at a time,
such as a content calendar or a hobby project
([the example](examples/boards/calendar.example.toml)). It may leave
`bug` out, and its review is off unless `[labels]` names a `review`
label. Every create still goes through propose and commit.

### Dates and custom fields

An item has a `start_date` and a `target_date`. `[fields]` maps a name
you choose to the tracker's own custom field, by its name or id: a Plane
work-item property, which belongs to one type, or a Jira
`customfield_*`. `describe_board` lists each field with its kind, its
options and the levels that carry it. `propose_item` and `update_item`
take values by your names: true or false, a number, text, an option name,
or a list of option names for a multi-select.

### Templates

A `[templates.<name>]` table saves restating the same item every time.
It sets the level (a story unless it says otherwise), the feature,
labels, custom-field values and the state. Its `title` is a pattern
filled from the item's date (`"{month} {year} Content"`), and its
`description` is a Markdown skeleton, where `{description}` marks the
request's own text. `propose_item(template=…)` fills an item from it; the
request's title, feature and dates win, and its labels and field values
are added. A template's `days` and `dates` are the weekday cadence the
`plan-cycle` skill plans by: a slot on each of those weekdays, and which
of the item's dates the slot's day sets.

### Caption rules

On some boards an item's description is the finished text of a post, and
another tool imports it and publishes it as written. A `[caption]` table
states what that text must meet:

- `max_hashtags` (required in the table): the most distinct hashtags the
  whole description may carry, counting any a template's skeleton adds.
- `max_length` (optional): the most characters.
- `link_prefix` (optional): the only kind of link it may carry, at most
  once, as a bare URL. It must start with `https://`.
- `notes_separator` (optional): a line of three or more dashes, such as
  `"------"`, that ends the caption. Below it, the description holds
  production notes, which the importing tool reads apart from the caption
  and never publishes. The rules above apply to the caption alone.
  Without it, a description has no notes part.

`describe_board` returns the table as `caption`, or `null` when the board
has none. The server does not enforce these rules: `propose_item` and
`update_item` take any description. The `draft-caption` skill does the
checking, before it shows a draft and again on the read-back.

## Hosts

### Claude Code

Load the repo as a plugin.
[.claude-plugin/plugin.json](.claude-plugin/plugin.json) registers the
skills and starts the server for the board config, or the directory of
them, in `AGENTIC_ADMIN_BOARD`, a path relative to the repo or an
absolute one. Every board's token goes in the environment. Start from an
empty directory outside any project, not the repo, so the repo's
developer `CLAUDE.md` stays out of the requester's context (Claude Code
also reads a `CLAUDE.md` in a parent directory):

```sh
export PLANE_API_KEY=...                       # or the Bitwarden variables above
export AGENTIC_ADMIN_BOARD=boards/<board>.toml      # or boards/, for every board
export AGENTIC_ADMIN_KNOWLEDGE=boards/<docs>.toml   # optional: the team's published docs (below)
T=mcp__plugin_agentic-administration_board__
K=mcp__plugin_agentic-administration_knowledge__
ENABLE_CLAUDEAI_MCP_SERVERS=false claude --plugin-dir /path/to/agentic_administration \
  --tools Skill --permission-mode manual \
  --allowedTools "${T}describe_board ${T}find_items ${T}get_item ${T}get_iteration ${T}propose_item ${K}search_docs ${K}get_doc" \
  --append-system-prompt "You are a team's backlog assistant. Every request is about one of the team's boards, never something to build or design here. New work starts with the intake skill, ending or planning a sprint with plan-sprint, planning a month or cycle of dated work from the board's templates with plan-cycle, and reviewing what's waiting with groom."
```

The requester just types the request; the skills (`/agentic-administration:intake`
and so on) never need typing. The framing line is what makes that work.
Without it, Claude Code reads "I'd like this automated" as a request to
build the automation ([the gate record](transcripts/2026-09-24-phase3-gate.md),
session A). The line names a first skill for each role: a requester's ask
goes to intake, a PM's "roll the sprint over" to plan-sprint, a PM's
"plan November" on a content calendar to plan-cycle, and a product
owner's "groom" to groom.

The other flags keep the session to the backlog. `--tools Skill` leaves
out Claude Code's other built-in tools (shell, files, web), and
`ENABLE_CLAUDEAI_MCP_SERVERS=false` leaves out the requester's claude.ai
connectors. The session gets the Skill tool and the board's eleven
tools, plus the two docs tools when `AGENTIC_ADMIN_KNOWLEDGE` is set. MCP
servers from the requester's own Claude Code configuration still load.
The pre-allowed tools write nothing, so `commit_item` still asks through
Claude Code's permission prompt, a second guard beside the skill's own
yes. `--permission-mode manual` keeps that prompt even when the
requester's default is auto mode, which would let writes through
([the record](transcripts/2026-09-28-phase6b-read-gate.md)). The server
reads the token environment when Claude Code starts, so after unlocking a
vault, restart Claude Code.

### Hermes

To run it from a chat platform through
[Hermes](https://github.com/NousResearch/hermes-agent), give it a profile
of its own: `hermes profile create po --no-skills`. Merge
[examples/hermes/config.fragment.yaml](examples/hermes/config.fragment.yaml)
into the profile's `config.yaml`, and copy
[examples/hermes/SOUL.md](examples/hermes/SOUL.md), the same framing
line, next to it. The fragment:

- starts the server over stdio with `uv run`, pointed at `boards/`, so one
  profile serves every board (name the files instead to serve only some);
- passes each board's token through `env`, read from the profile's
  `.env`, which also holds the profile's own Discord bot token, since
  each profile runs its own gateway;
- registers exactly the eleven tools (Hermes names them
  `mcp__board__<tool>`), plus the two docs tools in its optional
  `knowledge` block, which you leave out without docs;
- loads [skills/](skills/) in place, gives the chat platforms nothing
  else (no shell, files, web or memory), and holds every skill write for
  the operator's approval, so the agent can't swap a skill for its own
  copy.

If Hermes runs in Docker, mount the repo read-only and keep the
fragment's two `UV_*` lines, which put the venv on a writable path.
Hermes has no permission prompt for MCP tools, so the skill's own "wait
for yes" is the only guard before `commit_item`
([the record](transcripts/2026-09-26-phase4-gate.md)).

### The Claude Agent SDK

[examples/agent-sdk/chat.py](examples/agent-sdk/chat.py) is a terminal
chat built on the SDK. It loads the repo as a plugin, as the Claude Code
command does, with the same framing line. The session gets the board's
eleven tools, the docs tools and the Skill tool, nothing else: no shell,
files, web or memory, and no user or project settings. Reads run without
asking; each write asks for a `y` at the terminal. It needs a metered API
key, in `ANTHROPIC_API_KEY` or its Bitwarden item like the board token,
because the SDK's terms don't allow a claude.ai login for products built
on it:

```sh
export PLANE_API_KEY=...                       # or the Bitwarden variables above
export AGENTIC_ADMIN_BOARD=boards/<board>.toml      # or boards/, for every board
export AGENTIC_ADMIN_KNOWLEDGE=boards/<docs>.toml   # optional: the team's published docs
export ANTHROPIC_API_KEY=...                   # or ANTHROPIC_API_KEY_BW_ITEM
uv run --group agent-sdk python examples/agent-sdk/chat.py
```

The `agent-sdk` dependency group installs `claude-agent-sdk`, which
bundles the Claude Code CLI on macOS and Linux, so nothing else needs
installing there. Its Windows install carries no CLI: install Claude Code
first (`winget install Anthropic.ClaudeCode`), or a turn ends before it
starts.

### Microsoft Teams

[examples/teams/](examples/teams/) is a Teams bot in two parts: a bridge
with no Teams in it, and a thin bot over Microsoft's Teams SDK for
Python. It has run end to end on a laptop in Microsoft's Agents
Playground (2026-11-24); **it has not run in a real Teams tenant yet.**

[bridge.py](examples/teams/bridge.py) is the part of a
chat bot that has no chat platform in it. A host hands it each incoming
message with who sent it and which conversation it is in, and it keeps
**one agent session per conversation**: the first message starts the
session and each later one resumes it, across restarts. Turns in one
conversation run in order, `/new` starts a conversation over, and a
message delivered twice is dropped.

Each write waits for a yes: the bridge posts what the agent is about to
run and holds the turn until the person who sent it answers. Only "yes"
lets it through, and ten minutes of silence is a no.
The board server starts with each turn here, and a draft outlasts it: the
preview shown in one message is committed after the yes in the next.
[agent.py](examples/teams/agent.py) is its Agent SDK side: the SDK chat's
session, run a turn at a time, with the open-issues read allowed too.

**Whose usage pays** is read from the environment, and decides who is
served:

| The environment has | Turns run on | The bridge serves |
|---|---|---|
| `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, or `CLAUDE_CODE_USE_FOUNDRY` / `_BEDROCK` / `_VERTEX` switched on | Metered billing | The owner and the allow-list |
| None of them | The Claude plan login of whoever started the process | **The owner alone** |

A plan seat is one person's, and Anthropic's terms do not allow other
people's requests to be routed through it. So a person may run the
bridge on their own plan to try it, and the bridge refuses everyone else
until the process has a metered credential. Nothing else changes between
the two: the same code runs on Microsoft Foundry with
`CLAUDE_CODE_USE_FOUNDRY=1`, its resource and its model names set.

[terminal.py](examples/teams/terminal.py) drives the bridge with no chat
platform, a line a message, typed or piped:

```sh
export AGENTIC_ADMIN_BOARD=boards/<board>.toml      # or boards/; plus each board's token env
uv run --group agent-sdk python examples/teams/terminal.py
```

[bot.py](examples/teams/bot.py) is the bot. It works in **direct chats
only** for now: in a channel or a group chat Teams delivers only the
messages that @mention the bot, so a typed "yes" would never arrive, and
there the bot says so and does nothing. Teams waits 25 seconds for an
answer, so the bot answers Teams at once and runs the turn behind it: it
posts "Working on it…" when the turn starts and puts the agent's first
words in that message's place.

Who it serves comes from the environment:

| Variable | What it is |
|---|---|
| `TEAMS_OWNER` | The owner's Microsoft Entra object id. With none set the bot serves nobody, and tells each sender their own id so the owner's can be set |
| `TEAMS_ALLOWED` | More object ids, comma-separated. Served on metered billing only (the table above) |
| `TENANT_ID` | With it set, a message from any other tenant is dropped |
| `CLIENT_ID`, `CLIENT_SECRET`, `TENANT_ID` | The bot's own registration, read by the SDK. The secret may come from Bitwarden through `CLIENT_SECRET_BW_ITEM` |
| `AGENTIC_ADMIN_INSTRUCTIONS` | Optional: the team's own rules for the assistant, added after the framing line. For example, to answer what was asked and add no advice |

Three ways to run it, the first with no tenant at all:

```sh
export AGENTIC_ADMIN_BOARD=boards/<board>.toml      # or boards/; plus each board's token env
export TEAMS_OWNER=<object id>
uv run --group teams --group agent-sdk python examples/teams/bot.py --playground   # Microsoft's Agents Playground, on a laptop
uv run --group teams --group agent-sdk python examples/teams/bot.py --socket       # real Teams: the bot dials out, no public endpoint
uv run --group teams --group agent-sdk python examples/teams/bot.py                # real Teams: /api/messages on --port, behind HTTPS
```

`--playground` accepts requests nobody signed. It listens on 127.0.0.1
alone and refuses to start with a `CLIENT_ID` set. Start the Playground
in a second window with
`agentsplayground -e "http://127.0.0.1:3978/api/messages" -c "msteams"`.
What the first run there showed:

- **The Playground signs in a stand-in user**, whose name is not yours.
  With no `TEAMS_OWNER` set the bot answers with that user's id; set it
  to that.
- **Each board's token has to be exported in the window that starts the
  bot**, since the board server inherits its environment.
- **The Playground refuses a message in `extendedmarkdown`**, which real
  Teams takes, so with `--playground` the bot sends `markdown`. Tables
  and code blocks still render, and "Working on it…" is still edited
  into the answer.

Registering the bot
with Teams (an app registration in one tenant, the bot, the app
manifest, and whether the tenant allows custom apps and socket mode) is
Microsoft's side: see the SDK's own repository,
[microsoft/teams.py](https://github.com/microsoft/teams.py), and its
developer CLI. None of that has been run from here.

### Any other MCP host

Run the server over stdio and give the host the skills in
[skills/](skills/), plus the framing line from
[examples/hermes/SOUL.md](examples/hermes/SOUL.md):

```sh
uv run python -m server boards/<board>.toml
uv run python -m server boards/            # every board config in the directory
```

No board is read at start. The first tool call reads it, so a missing
token shows up as a tool error the agent can report.

## How it works

### Propose, then commit

Creating an item is two calls. `propose_item` checks the draft against
the board and returns a preview and a token that lasts 30 minutes.
`commit_item(token)` writes exactly that draft, and a retry returns the
same item rather than a duplicate. No tool deletes.

The draft is also kept as a small file for those 30 minutes, in
`~/.cache/agentic-administration/drafts` or the directory
`AGENTIC_ADMIN_DRAFTS` names, so the commit still finds it when the host
has restarted the server in between. It holds the item's title and
description; set the variable empty to keep drafts in memory alone.

The usual draft is an **intake record** ([schema/intake.py](schema/intake.py)):
one request's problem, outcome, constraints, urgency and related items,
plus the parts it becomes, each with a level, a title, Given/When/Then
acceptance criteria and a placement. `propose_item(intake=…, part=…)`
takes the item from the record and renders its Markdown description, so
the acceptance criteria always land in the item. A split, an epic plus
its stories, places each story under the epic with the parent `#epic`,
which resolves once the epic is committed.

### The skills

Each skill in [skills/](skills/) is a plain `SKILL.md`, with only `name`
and `description` in its frontmatter, so any host that loads skills reads
it.

- **`intake`** asks for the problem and the outcome, looks for related
  items on the board and in the team's docs, decides the shape, and hands
  off to a create skill, or to `plan-cycle` for a dated piece on a
  calendar board. When a published page already answers the request, it
  says so before filing anything.
- **`create-story`** and **`create-bug`** draft the Given/When/Then
  criteria with the requester, propose the item, and commit it after a
  yes.
- **`create-epic`** splits the request into an epic and its stories,
  takes one yes for the whole split, then files the epic first. It asks
  again only if an item's preview differs from what the requester saw.
- **`plan-sprint`** is the PM's rollover. It shows what's left in the
  current iteration and what's ready in the backlog. After one yes, it
  closes the old iteration, finds or creates the next (starting a Jira
  sprint on its first day), and moves the work. Tasks move with their
  story or bug.
  Where the host has the open-issues server, the plan also lists the
  open issues on the team's code host that no board item covers.
- **`plan-cycle`** plans a whole cycle on a board whose templates set a
  cadence, such as a content calendar: the cycle's epic and one item per
  dated slot. The PM edits the list, then sees the exact write-up of
  every item, field and call. After one yes, it finds or creates the
  cycle, files the epic and each item under it, and reads them back. Its
  ids come from the cycle, so a rerun finds what already landed.
- **`draft-caption`** writes an item's description when that description
  is a post's caption, on a board that states [caption rules](#caption-rules).
  It drafts the text, checks the whole description as it will land
  (hashtags, the one link, plain paragraphs, length) and shows it with
  the counts. After one yes, it writes the description to an existing
  item and reads it back, or hands the text to `plan-cycle` for a slot.
  It changes nothing else on the item. On a board with a
  `notes_separator`, it keeps the production notes below the line, or
  writes them when asked, and checks the caption above it alone.
- **`bulk-update`** makes one change to a set of items already on the
  board, such as a cycle's items moved to in progress or an epic's
  stories given a new date. It reads the set with a filter, leaves out
  the items already there or finished, and shows each item with its
  value now. After one yes, it updates each item and checks the set with
  one more read.
- **`groom`** is the product owner's pass over what carries the review
  label. Where the host has the docs, it first reads the team's review
  rules there, such as a definition of ready. It proposes fixes to each
  item's title, parent, feature or state, holds what isn't ready, and
  flags duplicates, naming the page behind each rule it applies. A page
  never adds a write the skill doesn't already make. After one yes, it
  signs each item off: it clears the label and moves a story, bug or task
  from the backlog to `todo`, where `plan-sprint` looks for ready work.

### Several boards

One server can serve all of a team's boards: point it at a directory. Each
board is named by its file (`boards/web-app.toml` is `web-app`), and a
TOML file there with no `backend`, such as a docs config, is skipped.
Every tool takes the `board` it acts on, which may be left out when there
is only one. With several, `describe_board()` lists them with their
descriptions, and every other call must name one. The skills use the
board a request names and otherwise ask. A preview names its board, and a
token proposed on one board never commits on another. Adding a board
means adding its file and restarting the server.

## Jira Cloud

Start from [examples/boards/jira.example.toml](examples/boards/jira.example.toml),
for a company-managed Scrum project. Jira's Basic auth pairs a classic
(unscoped) API token with the account's email: `token_env` names the
token's variable and `user_env` the email's. With both in one Bitwarden
item, the email can be the item's username:

```sh
export JIRA_API_TOKEN=... JIRA_USER=you@example.com
# or: export JIRA_API_TOKEN_BW_ITEM="<item>" JIRA_USER_BW_ITEM="<item>" JIRA_USER_BW_FIELD=username BW_SESSION=$(bw unlock --raw)
uv run python -m adapters.jira describe boards/<board>.toml
```

Jira's default issue types are Epic, Story, Task, Bug and Sub-task. The
example maps Epic, Story and Bug to the levels of the same name, and
Sub-task to the model's Task. Many sites add types of their own, such as
a Feature. A level maps to a type by where the type sits in the
hierarchy, not by its name, and `describe` refuses one at the wrong
level. Jira's custom levels sit above Epic, never between Epic and
Story, so the model's Feature collapses, even on a site with a Feature
type. A type above Epic, whatever its name, can be the model's
Initiative; without one, Initiative collapses too. Statuses change
through transitions. A new project's workflow has To Do, In Progress and
Done, so add Backlog and Cancelled (Cancelled in the Done category): each
state needs a status of its own, since two on one status read back as
one of them. Let every status move to each new one, since an item is
created first and then moved to Backlog, and give each a column on the
board; `describe` checks neither ([SETUP.md](SETUP.md), step 5). The
board's sprints are the iterations. The
target date is the due date and the start date is the field named "Start
date"; a custom field shows up only once it is on one of the project's
screens. The adapter labels each item `xid:<external_id>`, so a retried
write finds the item it already made. The live runs used a Premium
trial site; nothing in the example config needs Premium, but Free and
Standard haven't been run.

## ClickUp

The ClickUp adapter passed the [conformance suite](conformance/README.md)
on a throwaway Space on 2026-11-24, with one case skipped because custom
fields are not wired. That is one Space on one plan, so run the suite on
a throwaway Space of your own before a real one. Start from
[examples/boards/clickup.example.toml](examples/boards/clickup.example.toml):

```sh
export CLICKUP_API_TOKEN=...   # a personal token (pk_…)
uv run python -m adapters.clickup describe boards/<board>.toml
```

The board is **one Space**. A personal token sees every Space its owner
does, so the adapter checks each task it reads against the configured
Space and treats one outside it as not found. A level is a task type
(ClickUp's standard task is `Task`; a custom task type goes by its name)
or a marker tag, and each `type` level needs a type of its own. States
are the Space's statuses and labels its tags, which ClickUp stores in
lowercase. The sprints are the Lists of the Folder that `sprint_folder`
names, and a sprint's state comes from its start and end. A task's key is
its custom task id, where the Space has a prefix.

What the writes do:

- **A new item goes into the List `list` names**, unless it has a parent.
  ClickUp keeps a subtask in its parent's List, so a child goes there.
- **The idempotency key is a text custom field**, named by `xid_field`,
  so a retried write finds the item it already made. ClickUp's API cannot
  make a custom field: add a short text field to the Space, which puts it
  on every List.
- **Clearing a label sends a DELETE.** ClickUp takes a tag off a task
  with `DELETE /task/{id}/tag/{name}` and has no other way. The task
  stays, and so does the tag in the Space. It is the only DELETE anywhere
  in this repository, and the transport refuses every other one.
- **A task enters a sprint by being added to its List** (ClickUp's Tasks
  in Multiple Lists), so it stays in its own List too. The API cannot
  make a sprint or close one: ClickUp's sprint Folder makes the next
  sprint and a sprint closes when its end passes, so the adapter finds a
  sprint by name and says so when asked for more.
- **A tag the Space lacks is made first.** That happens for a collapsed
  feature's tag, the first time the feature is named.
- **A tag with a slash in its name cannot be added to a task, or taken
  off one.** The tag's name is part of the request's address, and
  ClickUp answered 404 or 400 to the slash percent-encoded, raw and
  double-encoded (2026-11-24). The adapter refuses such an update before
  it writes anything, and a slash tag already on a task stays through any
  other update. Add or remove one in ClickUp.

Not there yet: custom fields, links and a container level.

## Publishing docs to Confluence (optional)

To publish a folder of Markdown to Confluence (one way: git stays the
source), copy
[examples/knowledge/confluence.example.toml](examples/knowledge/confluence.example.toml)
to `boards/<name>.toml`. It uses the same site, token and email as a Jira
board config. Then:

```sh
uv run python -m knowledge publish docs/ --config boards/<name>.toml           # dry run: reads, plans, writes nothing
uv run python -m knowledge publish docs/ --config boards/<name>.toml --apply   # writes
```

Each folder becomes a page, with its `index.md` (or `README.md`) as the
body, and each other `.md` file becomes a page under it. The tree goes
under the page named by `space.parent`. A tree is known by its
`publish.label`: the publisher counts a page as part of the tree only if
it carries that label, so trees can share a parent page but each needs a
label of its own. A page's title is its first `#` heading, or else its
file name, and relative links between files become links between pages.
An Obsidian vault's links come along too: a `[[wikilink]]` lands on the
note it names (a file by name or path, or a folder by its `index.md`),
front matter becomes a table at the top of the page whose values link
where they name a page, and each page ends with "Linked from", the pages
that link to it. A re-run writes only what changed. A page whose file is gone is reported
for a person to archive, and nothing is ever deleted. Each run writes at
most `publish.max_writes` pages, and the next run picks up the rest.
Images aren't published yet.

To publish on every push instead, copy
[examples/knowledge/publish-docs.yml](examples/knowledge/publish-docs.yml)
into the docs repo's `.github/workflows/`. Its header lists the config
file and the two repository secrets it needs. It has run on GitHub's
runners ([the run](conformance/README.md#the-publish-docsyml-example-on-githubs-runners-2026-10-26)).

Agents read the published docs through a second MCP server, `knowledge`,
with two read-only tools. `search_docs(query, k)` returns up to `k`
pages, best first, each with its id, title, URL and an excerpt.
`get_doc(ref)` reads one page, by that id or URL, as Markdown. They see
only the pages the same config publishes: its space, carrying its label.
Search is Confluence's own ranked search, so a page published a moment
ago may take a few seconds to show up. The plugin starts this server with
the config in `AGENTIC_ADMIN_KNOWLEDGE`; with none, it serves no tools,
so a team without docs sets nothing:

```sh
uv run python -m knowledge serve --config boards/<name>.toml   # stdio
```

## Open issues from a code host (optional)

A team that tracks code issues beside its board can let the planner see
them. A third server, `issues`, has one read tool:
`find_open_issues(limit)` lists a repository's open issues, most recently
updated first, each with its number, title, URL, labels, the day it was
last updated and `item_keys`, the board keys its text names. Pull
requests are left out, closed issues are never read, and the server
writes nothing.

Copy [examples/issues/github.example.toml](examples/issues/github.example.toml)
to `boards/<name>.toml`. It names the repository, the environment
variable that holds a token, and a pattern that finds a board key in an
issue's text (a footer line such as `Board: AA-12`). The token needs
read access to that repository's issues and nothing else.

**Azure DevOps** has no issues of its own, so there the open items are a
repository's active pull requests. Copy
[examples/issues/azure-devops.example.toml](examples/issues/azure-devops.example.toml)
instead: it names the organization, then `Project/repository`, or
`Project/*` for every repository in the project. The tool and the skill
are the same, with three differences in what comes back: each entry is a
pull request, its day is the day it was opened (a list carries no
last-updated date), and a board key is looked for in its title, then its
source branch, then its description, of which a list returns only the
first 400 characters. The token is a personal access token scoped to
that one organization with Code: Read, or a Microsoft Entra token with
`auth = "bearer"`, which lasts about an hour and is not renewed here.
This source is written from Microsoft's REST reference and has not read
a live organization yet.

Another code host is one class with one method
([issues/source.py](issues/source.py)).

`plan-sprint` uses the tool when the host has it: it shows the PM the
open issues that no board item covers, and changes none of them. The
plugin starts this server with the config in `AGENTIC_ADMIN_ISSUES`;
with none, it serves no tools:

```sh
uv run python -m issues serve --config boards/<name>.toml   # stdio
```

## Telemetry (optional)

Off by default: the plugin and the examples start the servers with no
telemetry, and nothing is sent anywhere. A host that runs an
[OpenTelemetry](https://opentelemetry.io/) Collector can turn it on for
its own servers.

**What is sent.** The `mcp` SDK makes one span for each message a server
receives (`initialize`, `tools/list`, `tools/call find_items`). A tool
call's span carries the tool's name, the protocol version and the request
id. It carries no arguments and no results, so no item text. This repo
adds no span, metric or log record of its own.

**Turning it on.** Add the `otel` dependency group and the wrapper to the
host's server command, and name the Collector in the server's environment:

```sh
uv run --group otel opentelemetry-instrument python -m server boards/<name>.toml
```

```sh
OTEL_SERVICE_NAME=agentic_administration
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=none
OTEL_LOGS_EXPORTER=none
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://<collector>:4318
OTEL_EXPORTER_OTLP_TIMEOUT=2
OTEL_BSP_SCHEDULE_DELAY=1000
```

The same goes for `python -m knowledge serve` and `python -m issues serve`.
A host passes these in the server's own `env`: Claude Code hands its
environment to no MCP server.

- **The exporter is `otlp`, never `console`.** Standard out is the MCP
  protocol; a span printed there breaks the session.
- **`OTEL_EXPORTER_OTLP_TIMEOUT` is in seconds** in the Python SDK. It
  bounds how long a server takes to exit when no Collector answers: about
  7 seconds without it, about 1 second at `2`. Calls are answered either
  way.
- **`OTEL_BSP_SCHEDULE_DELAY` is in milliseconds.** Spans leave in
  batches, every 5 seconds unless this says otherwise. A server whose
  input is closed sends what it holds before it exits. A server that is
  killed sends nothing more: at `1000`, the span of a call that ended 2.5
  seconds before the kill had already left; at the default it was lost.
- **No web-request spans, on purpose.** The group holds no
  instrumentation package. `opentelemetry-instrumentation-urllib` would
  add a span for each request to the tracker with its full URL, whose
  query string can carry search text, and it adds a trace header to those
  requests. Without it, the tracker sees the same requests as before.
- **Cost:** the first answer came after about 0.5 seconds, against about
  0.3 without the wrapper.

**Taking it out.** Drop `--group otel opentelemetry-instrument` from the
command, or set `OTEL_SDK_DISABLED=true`, which sends nothing.

Seen on one machine against a local stand-in for the Collector, with the
`issues` server and a test driver. Not tried: a real Collector, a real
host, a failing call's span, and whether a host's own trace continues
into a server's spans (the SDK reads a `traceparent` from a request's
`_meta`).

## Proving an adapter

The conformance suite proves an adapter against a **throwaway** project
with real writes, never a delete:

```sh
uv run python -m conformance boards/<board>.toml --dry-run   # list the cases
uv run python -m conformance boards/<board>.toml
uv run python -m conformance.knowledge boards/<name>.toml    # the publisher, under a fresh, empty parent page
```

[conformance/README.md](conformance/README.md) has the cases and the
dated results. A new tracker is a new adapter written against
[adapters/base.py](adapters/base.py) and proven by this suite.
[adapters/README.md](adapters/README.md) is the guide to writing one:
the interface and its errors, the rules every adapter keeps, the fake
transport and the wiring.

## Evidence

Each claim above has a dated record in the repo:

- **Adapters:** Plane and Jira Cloud pass the conformance suite live, and
  the Confluence publisher passes its own
  ([results](conformance/README.md#results)).
- **Intake from a plain conversation:** a correctly placed story, with
  acceptance criteria and the review label, filed from Claude Code
  ([record](transcripts/2026-09-24-phase3-gate.md)) and again from
  Discord through Hermes ([record](transcripts/2026-09-26-phase4-gate.md)).
- **Sprint rollover** on both trackers through the Agent SDK example, with
  one yes from the PM ([record](transcripts/2026-10-02-phase6-gate.md)).
- **Docs before duplicates:** intake found a published page that
  answered a request and answered from it, in Claude Code
  ([record](transcripts/2026-09-28-phase6b-read-gate.md)) and through
  Hermes ([record](transcripts/2026-10-03-hermes-docs-run.md)).
- **A real board:** the first run on a real, non-software board, including
  groom's sign-off ([record](transcripts/2026-10-05-food-content-week.md)).
- **Team rules from a docs graph:** groom in Claude Code read a definition
  of ready published from Obsidian-style Markdown, followed its link to
  the standard it names, and gave five Jira items the outcomes predicted
  before the run, citing each rule's page. It left out a page's request
  for writes the skill doesn't make
  ([record](transcripts/2026-10-26-groom-graph-run.md)).
- **Several boards and a calendar:** one agent over two boards asked which
  board when a request named none, then planned a month of a real content
  calendar, 27 items, after one yes, and the read-back matched
  ([record](transcripts/2026-10-13-phase6c-gate.md)).
- **Setup from a fresh directory:** an agent with no context followed
  [SETUP.md](SETUP.md) from the repo's URL to a fitted config and a
  launcher, without asking for a token. The chat it set up then groomed
  one Jira item and filed another, each after a yes. The author played the
  admin, so a stranger's run is still to come
  ([record](transcripts/2026-10-26-setup-self-test.md)).
- **Open issues in a rollover plan:** with the `issues` server on a
  private repository, `plan-sprint` listed the one hand-filed issue that
  no board item covered, and wrote nothing after a no
  ([record](transcripts/2026-11-15-open-issues-gate.md)).
- **ClickUp:** `describe` fitted a config to one live Space, and the
  searches, the single-item reads and the sprint reads answered, with
  nothing but GETs sent (2026-11-23). The conformance suite then passed on
  a throwaway Space: 9 cases, with `fields` skipped (2026-11-24,
  [results](conformance/README.md#results)).
- **The Teams bot, in Agents Playground:** on a laptop, one chat read two
  ClickUp boards, kept the thread from message to message and listed a
  sprint of 85 items in one answer. On a throwaway Space it filed a
  story through `intake`, with the yes arriving in a later message than
  the preview, then added a label, moved the state, commented and
  cancelled, each after a yes, and refused to delete. It declined a write
  on a board whose config leaves the write keys out (2026-11-24). It has
  not run in a Teams tenant.
- **The APIs themselves:** dated read-only probes of each tracker
  ([probes/](probes/README.md)).

Not yet run live: the `parent` and `label` level forms; Jira below
Premium; a team's own Jira board, since every Jira run used a throwaway
project; the setup by someone other than the author; an open issue
that names a board key or is tied to its item only by a link; the Azure
DevOps source, against any organization; any ClickUp write, and its reads
on one Space only.

## Development

```sh
uv sync            # dev deps (pytest) into .venv
uv run pytest      # offline, never a live tracker; live checks are probes/ and conformance/
uv run --group teams pytest   # the same, plus the Teams bot's tests against Microsoft's SDK (CI runs this one)
```

CI runs the same two, with `uv sync --locked`, on every push to `main`
and every pull request ([.github/workflows/test.yml](.github/workflows/test.yml)).
Each release is listed in [CHANGELOG.md](CHANGELOG.md).

The one runtime dependency is the official
[`mcp`](https://pypi.org/project/mcp/) SDK (v2), for the servers; the
model, config, intake schema and adapters are standard library only.
Comments and docs cite design decisions as `roadmap/14 D<n>`: that design
doc lives in the author's private research repo, and each decision's
effect is in the code, its tests and this README. [CLAUDE.md](CLAUDE.md)
is the contract for coding agents working on the repo.

```
agentic_administration/
├── .claude-plugin/    # plugin.json: the skills and the three MCP servers as a Claude Code plugin
├── .github/workflows/ # test.yml: the offline tests on every push and pull request
├── server/            # the board MCP server, the canonical model, the board config, secrets
├── adapters/          # base.py (the interface and errors), plane/, jira/, clickup/, README.md (writing one)
├── skills/            # intake, create-story, create-bug, create-epic, plan-sprint, plan-cycle, draft-caption, bulk-update, groom
├── schema/            # the intake record and its Markdown rendering
├── knowledge/         # the Markdown → Confluence publisher and the docs MCP server
├── issues/            # the open-issues MCP server: one read tool over a code host
├── conformance/       # the live adapter and publisher suites, with dated results
├── examples/          # board configs, the Hermes wiring, the Agent SDK chat, the publisher config and CI job, the open-issues config
├── probes/            # dated read-only API checks
├── transcripts/       # dated summaries of live sessions
├── tests/             # offline tests
└── boards/            # your real configs (gitignored)
```

## License

MIT — see [LICENSE](LICENSE).
