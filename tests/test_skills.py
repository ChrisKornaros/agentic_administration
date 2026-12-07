"""The product skills in skills/: the frontmatter every host reads, the tools
they call (only the board server's eleven, the knowledge server's two and
the issues server's one),
intake's retrieval all in its context step, the intake records they show the
model, which must pass the schema so the examples teach a valid shape, the
arguments they pass, which must be the tools' own, plan-sprint's order (reads
and one yes, then close, create, move), plan-cycle's (reads and checks and
one yes, then the cycle, the epic, its slots and a read-back) and groom's
(reads and one yes, then a fresh read before each update), draft-caption's
(reads and one yes, then one update and a read-back; its worked examples must
meet the calendar example's own caption rules, and the second keeps the filed
caption above the notes separator), and bulk-update's (filtered reads and one
yes, then the updates and one more read)."""

import json
import re
from datetime import date
from pathlib import Path

import pytest
from mcp import Client

from issues.mcp_app import build as build_issues
from knowledge.mcp_app import build as build_docs
from schema.intake import NAME, SIBLING, Intake
from server import titlecase
from server.config import DESCRIPTION_SLOTS, WEEKDAYS, DateRule, ItemCase, load
from server.mcp_app import build
from server.model import Materialization
from server.service import Boards
from tests.fake_github import FakeGitHub
from tests.test_docs import DOC_TOOLS, published
from tests.test_issues import ISSUE_TOOLS, reader
from tests.test_mcp_app import TOOLS
from tests.test_service import service

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
CREATE = {"create-story": {"story"}, "create-bug": {"bug"}, "create-epic": {"epic", "story"}}
NAMES = ["intake", *CREATE, "plan-sprint", "plan-cycle", "groom", "draft-caption", "bulk-update"]
READS = {"describe_board", "find_items", "get_item", "get_iteration", *DOC_TOOLS, *ISSUE_TOOLS}
ROLLOVER = ["close_iteration", "create_iteration", "move_to_iteration"]  # Jira: one active sprint
CALL = re.compile(r"\b([a-z]+(?:_[a-z]+)+)\(")  # describe_board(), propose_item(intake=…)
ARGS = re.compile(r"\b([a-z]+(?:_[a-z]+)+)\(([^()]*)\)")  # a call and its arguments
KEYWORD = re.compile(r"(?:^|,)\s*([a-z_]+)=")
ITERATION_READ = re.compile(r'find_items\(iteration="[^"]*"(?:, limit=(\d+))?\)')
FULL_READ = {  # a read that must see everything: an iteration's items, the review queue
    "plan-sprint": ITERATION_READ,
    "plan-cycle": ITERATION_READ,
    "groom": re.compile(r'find_items\(label="[^"]*"(?:, limit=(\d+))?\)'),
}
CYCLE_ITEM = re.compile(r"`(\d{8}-cycle)/(([a-z]+)-(\d{4}-\d{2}-\d{2}))`")  # plan-cycle's example external id
JSON_BLOCK = re.compile(r"```json\n(.*?)```", re.S)
ENTRY = ["intake", "plan-sprint", "plan-cycle", "groom", "draft-caption", "bulk-update"]  # each starts a request, so each picks its board (D43)
BOARD_STEP = (
    "If it returns `boards`, the server serves several. Use the board the request names, by its name, its project "
    "or its description. If it names none, list the boards with their descriptions and ask which one. Don't choose "
    'one yourself. Then call `describe_board(board="<board>")` and keep that result instead. Pass that `board` on '
    "every call, and name the board in everything you show before a yes."
)
ON_INTAKES_BOARD = ("Work on the board intake chose: pass that `board` on every call, and name the board in "
                    "everything you show before a yes.")
INTAKE_ID = re.compile(r"\d{8}-[a-z0-9-]+")  # the skills' convention: YYYYMMDD-<slug>
TEXT_BLOCK = re.compile(r"```text\n(.*?)```", re.S)  # draft-caption's worked example
HASHTAG = re.compile(r"#(\w+)", re.ASCII)  # `#` then letters, digits or underscores, anywhere
URL = re.compile(r"https?://\S+")
MARKDOWN_BLOCK = re.compile(r"^(?:# |- |\* |> |\d+\.)", re.M)  # a heading, a list item, a quote
DASH_LINE = re.compile(r"^-{3,}$", re.M)  # where the importing tool splits a caption from its notes


def read(name: str) -> tuple[dict[str, str], str]:
    text = (SKILLS / name / "SKILL.md").read_text()
    assert text.startswith("---\n"), f"{name}: no frontmatter"
    head, _, body = text[4:].partition("\n---\n")
    return dict(line.split(": ", 1) for line in head.splitlines()), body


def examples(body: str) -> list[Intake]:
    records = [json.loads(block) for block in JSON_BLOCK.findall(body)]
    return [Intake.from_dict(r).check() for r in records if "parts" in r]


def test_the_skill_set():
    assert sorted(p.name for p in SKILLS.iterdir() if p.is_dir()) == sorted(NAMES)


@pytest.mark.parametrize("name", NAMES)
def test_frontmatter_is_the_portable_subset(name):
    meta, _ = read(name)
    assert set(meta) == {"name", "description"}
    assert meta["name"] == name and re.fullmatch(r"[a-z0-9-]{1,64}", name)
    assert 0 < len(meta["description"]) <= 1024


@pytest.mark.parametrize("name", NAMES)
def test_a_skill_calls_only_the_servers_tools(name):
    _, body = read(name)
    calls = set(CALL.findall(body))
    known = TOOLS | DOC_TOOLS | ISSUE_TOOLS
    assert calls and calls <= known, f"not server tools: {sorted(calls - known)}"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_a_skill_passes_only_arguments_its_tool_takes(tmp_path):
    svc, _, _ = service()
    docs, _ = published(tmp_path)
    params: dict[str, set[str]] = {}
    for server in (build(Boards([svc])), build_docs(docs), build_issues(reader(FakeGitHub()))):  # the schemas a host sees
        async with Client(server) as client:
            params |= {t.name: set(t.input_schema.get("properties", {})) for t in (await client.list_tools()).tools}
    for name in NAMES:
        for tool, args in ARGS.findall(read(name)[1]):
            unknown = set(KEYWORD.findall(args)) - params[tool]
            assert not unknown, f"{name}: {tool} takes no {sorted(unknown)}"


@pytest.mark.parametrize("name", NAMES)
def test_every_skill_works_on_one_named_board(name):
    body = " ".join(read(name)[1].split())  # the sentences, whatever the line breaks
    if name in ENTRY:  # the same words everywhere: ask unless the request names the board
        assert BOARD_STEP in body
    else:  # a create skill runs after intake, which carries the board to it
        assert name in CREATE and ON_INTAKES_BOARD in body
    if name == "intake":
        assert "Carry the board and the record" in body


def test_intake_retrieves_only_in_its_context_step():
    _, body = read("intake")
    before, sep, rest = body.partition("## 3. Context provider")
    step, _, after = rest.partition("\n## 4.")
    assert sep and {"find_items", "search_docs", "get_doc"} <= set(CALL.findall(step))
    assert not {"find_items", *DOC_TOOLS} & set(CALL.findall(before + after))  # swap a provider in one place
    assert step.index("search_docs(") < step.index("get_doc(")  # an excerpt is read in full before use


def test_groom_reads_the_team_rules_in_one_step_before_the_review():
    _, body = read("groom")
    before, sep, rest = body.partition("## 3. Read the team's rules")
    step, _, after = rest.partition("\n## 4.")
    assert sep and {"search_docs", "get_doc"} <= set(CALL.findall(step))
    assert not DOC_TOOLS & set(CALL.findall(before + after))  # swap a provider in one place
    assert step.index("search_docs(") < step.index("get_doc(")  # an excerpt is read in full before use
    assert "A page never adds a write." in " ".join(step.split())  # a page shapes the review, never widens it


def test_intake_hands_off_to_every_skill_that_files():
    _, body = read("intake")
    assert all(name in body for name in [*CREATE, "plan-cycle"])  # a dated piece goes to plan-cycle


@pytest.mark.parametrize("name", CREATE)
def test_a_create_skill_proposes_before_it_commits(name):
    _, body = read(name)
    assert body.index("propose_item(") < body.index("commit_item(")


def test_plan_sprint_plans_on_reads_then_writes_in_rollover_order():
    _, body = read("plan-sprint")
    plan, sep, rollover = body.partition("## 5. Roll over")
    assert sep, "plan-sprint has no rollover section"
    assert "yes" in plan and set(CALL.findall(plan)) <= READS  # the PM's yes comes before any write
    assert 'find_items(iteration="<next>"' in plan  # an existing next one is read, never assumed empty
    order = [rollover.index(f"{tool}(") for tool in ROLLOVER]
    assert order == sorted(order)


def test_plan_sprint_reads_the_code_host_in_one_item_and_never_names_one():
    _, body = read("plan-sprint")
    before, sep, rest = body.partition("5. **Read the open issues on the team's code host,**")
    item, _, after = rest.partition("\n## 4.")
    assert sep and {"find_open_issues", "find_items", "get_item"} <= set(CALL.findall(item))
    assert not ISSUE_TOOLS & set(CALL.findall(before + after))  # swap a provider in one place
    assert "when you have the `find_open_issues` tool" in " ".join(item.split())  # a host without it skips the item
    assert not re.search(r"github|gitlab|bitbucket", body, re.I)  # the skill is the same on any code host
    assert "Open issues with no board item" in after  # the plan shows them


@pytest.mark.parametrize("name", [n for n in NAMES if n != "plan-sprint"])
def test_no_other_skill_reads_the_code_host(name):
    assert not ISSUE_TOOLS & set(CALL.findall(read(name)[1]))


def test_plan_cycle_checks_on_reads_then_files_the_epic_before_its_slots():
    _, body = read("plan-cycle")
    plan, sep, write = body.partition("## 5. Write")
    assert sep, "plan-cycle has no write section"
    # propose_item writes nothing, so the plan may check drafts against the board before the PM's yes
    assert "yes" in plan and set(CALL.findall(plan)) <= READS | {"propose_item"}
    assert 'find_items(iteration="<cycle>"' in plan  # an existing cycle is read, never assumed empty
    epic, slot = write.index('part="epic"'), write.index('part="<part>"')
    assert write.index("create_iteration(") < epic < write.index("commit_item(") < slot  # the epic is their parent
    assert write.rindex("commit_item(") < write.index("get_item(")  # the read-back comes after the writes


def test_plan_cycle_plans_by_the_cadence_the_config_carries():
    _, body = read("plan-cycle")
    assert all(f"`{rule.value}`" in body for rule in DateRule)
    assert all(f"`{key}`" in body for key in ("level", "days", "dates"))
    assert f"`{WEEKDAYS[0]}` to `{WEEKDAYS[-1]}`" in body
    assert all(f"`{{{slot}}}`" in body for slot in DESCRIPTION_SLOTS)


def test_plan_cycle_examples_fit_the_calendar_example():
    _, body = read("plan-cycle")
    cfg = load(ROOT / "examples" / "boards" / "calendar.example.toml")
    found = CYCLE_ITEM.search(body)
    assert found, "plan-cycle shows no example external id"
    plan_id, part, template, day = found.groups()
    assert INTAKE_ID.fullmatch(plan_id) and NAME.fullmatch(plan_id) and NAME.fullmatch(part)
    first, slot = date.fromisoformat(f"{plan_id[:4]}-{plan_id[4:6]}-{plan_id[6:8]}"), date.fromisoformat(day)
    assert first.day == 1 and (slot.year, slot.month) == (first.year, first.month)  # a YYYYMM cycle's first day
    assert WEEKDAYS[slot.weekday()] in cfg.templates[template].days
    epic = next(t for t in cfg.templates.values() if t.level.value == "epic")
    assert f'("{epic.title_for(first)}")' in body
    placeholder = f"{template.title()} For {slot:%A, %B} {slot.day}"
    assert f'"{placeholder}"' in body and titlecase.suggest(placeholder, ItemCase.TITLE) is None


def test_groom_reviews_on_reads_then_rereads_before_each_update():
    _, body = read("groom")
    review, sep, apply = body.partition("## 6. Apply")
    assert sep, "groom has no apply section"
    assert "yes" in review and set(CALL.findall(review)) <= READS  # the PO's yes comes before any write
    assert apply.index("get_item(") < apply.index("update_item(")  # labels replace the whole set


def test_the_skills_read_a_board_without_a_bug_level_or_review():
    # D39 / D40: describe_board reports capabilities.levels.bug as absent and review_label as null
    absent = f"`{Materialization.ABSENT.value}`"
    assert all(absent in read(name)[1] for name in ("intake", "create-bug", "create-epic"))
    assert "If `review_label` is null" in read("groom")[1]
    assert "`review_label`: null" in read("intake")[1]


@pytest.mark.parametrize("name", FULL_READ)
def test_a_full_read_has_a_generous_limit(name):
    limits = FULL_READ[name].findall(read(name)[1])
    assert limits and all(limit and int(limit) >= 100 for limit in limits)  # the tool's default is 20


@pytest.mark.parametrize("name", CREATE)
def test_every_example_record_is_valid_and_ordered(name):
    records = examples(read(name)[1])
    assert records, f"{name} shows no example record"
    for rec in records:
        assert INTAKE_ID.fullmatch(rec.id)
        assert {p.level.value for p in rec.parts} == CREATE[name]
        # the examples model a title-case board, so they would draw no D14 warning
        assert [p.title for p in rec.parts if titlecase.suggest(p.title, ItemCase.TITLE)] == []
        seen: set[str] = set()
        for p in rec.parts:  # a sibling parent is committed first, so it must come first
            parent = p.placement.parent or ""
            assert not parent.startswith(SIBLING) or parent[1:] in seen
            seen.add(p.part)


def test_draft_caption_reads_then_writes_only_the_description():
    _, body = read("draft-caption")
    draft, sep, write = body.partition("## 6. Write it and read it back")
    assert sep, "draft-caption has no write section"
    assert "yes" in draft and set(CALL.findall(draft)) <= READS  # the yes comes before the one write
    assert set(CALL.findall(body)) - READS == {"update_item"}  # its only write
    updates = [args for tool, args in ARGS.findall(body) if tool == "update_item"]
    assert updates and all(set(KEYWORD.findall(args)) == {"ref", "description"} for args in updates)
    assert write.index("update_item(") < write.index("get_item(")  # the read-back comes after the write
    assert "If `caption` is null" in body  # no rules, no draft: it never invents limits


def test_draft_caption_example_meets_the_calendar_examples_rules():
    _, body = read("draft-caption")
    cfg = load(ROOT / "examples" / "boards" / "calendar.example.toml")
    rules, post = cfg.caption, cfg.templates["post"]
    example, _ = TEXT_BLOCK.findall(body)
    landed = post.description_with(example)  # the template's skeleton adds hashtags of its own, and they count
    assert landed != example.strip() and example.strip() in landed
    tags = {tag.lower() for tag in HASHTAG.findall(landed)}
    assert len(tags) == rules.max_hashtags  # the example sits at the limit, as its text says
    [url] = URL.findall(landed)
    assert url.startswith(rules.link_prefix) and f"\n{url}\n" in landed  # bare, on its own line
    assert "](" not in landed and not MARKDOWN_BLOCK.search(landed)
    assert len(landed) <= rules.max_length
    assert landed.splitlines()[-1].split() == [w for w in landed.splitlines()[-1].split() if w.startswith("#")]
    assert all(f"`{key}`" in body for key in ("max_hashtags", "max_length", "link_prefix", "notes_separator"))


def test_draft_caption_notes_example_keeps_the_filed_caption_above_the_line():
    _, body = read("draft-caption")
    cfg = load(ROOT / "examples" / "boards" / "calendar.example.toml")
    rules, post = cfg.caption, cfg.templates["post"]
    example, with_notes = TEXT_BLOCK.findall(body)
    # the whole description sent: the caption, a blank line, the separator, a blank line, the notes
    caption, sep, notes = with_notes.strip().partition(f"\n\n{rules.notes_separator}\n\n")
    assert sep and notes and caption == post.description_with(example)  # the filed caption, kept exactly as read
    assert not DASH_LINE.search(caption) and not DASH_LINE.search(notes)  # the one line the importer splits at
    assert f"`{rules.notes_separator}`" in body and "`---`" in body  # a read may show the line as ---
    # no separator, no notes: it never makes up a notes part
    assert "When `notes_separator` is null and the request asks for notes" in " ".join(body.split())


def test_plan_cycle_points_a_slots_caption_at_draft_caption():
    assert "draft-caption" in read("plan-cycle")[1]
    assert "`notes_separator`" in read("plan-cycle")[1]  # the notes ride the slot's description


def test_plan_sprint_cancels_leftovers_only_after_the_close():
    _, body = read("plan-sprint")
    plan, _, rollover = body.partition("## 5. Roll over")
    assert "Cancelled instead of carried over, when the PM asks." in " ".join(plan.split())
    assert rollover.index("close_iteration(") < rollover.index('update_item(ref="<key>", state="cancelled")')


def test_bulk_update_selects_on_filtered_reads_then_updates_after_one_yes():
    _, body = read("bulk-update")
    select, sep, change = body.partition("## 4. Change")
    assert sep, "bulk-update has no change section"
    assert "yes" in select and set(CALL.findall(select)) <= READS  # the yes comes before any write
    assert set(CALL.findall(body)) - READS == {"update_item"}  # its only write
    assert "Don't list the whole board." in body and "find_items()" not in body  # every read has a filter
    limits = re.findall(r"find_items\([a-z]+=\"[^\"]*\"(?:, limit=(\d+))?\)", body)
    assert limits and all(limit and int(limit) >= 100 for limit in limits)  # the tool's default is 20
    check = change.partition("## 5. Check")[2]
    assert change.index("update_item(") < change.index("## 5. Check") and "find_items(" in check
    assert "Nothing is deleted" in body
