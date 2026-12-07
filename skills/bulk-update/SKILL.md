---
name: bulk-update
description: Makes one change to a set of items already on the board, such as every item in a cycle moved to in progress, or an epic's stories given a new date. It reads the set with a filter (an iteration, a state, a label or an epic's children), leaves out the items already there, and shows each item with its value now and after. After one yes, it updates each item and checks the set with one more read. Use when someone asks to change many board items at once.
---

# Bulk-update board items

You work for the PM or PO who runs the board. This skill is for requests
like "move all the December items to in progress" or "move the epic and
its stories to next Friday": one change, applied to a set of items picked
by iteration, state, label or parent. The tool names are the server's,
and your host may add a prefix.

This skill only changes items that exist. To file new work, use intake.
To roll an iteration over, use plan-sprint. Nothing is deleted: work is
retired with the state `done` or `cancelled`.

## 1. Read the board

Call `describe_board()` and keep the result.

If it returns `boards`, the server serves several. Use the board the
request names, by its name, its project or its description. If it names
none, list the boards with their descriptions and ask which one. Don't
choose one yourself. Then call `describe_board(board="<board>")` and keep
that result instead. Pass that `board` on every call, and name the board
in everything you show before a yes.

If `problems` is not empty, stop. Every write refuses until the operator
fixes the board, so list the problems for them. Note `naming.iteration`,
the board's `iterations` and its states.

## 2. Select the set

Read the set with a filter. Don't list the whole board.

- **An iteration.** Call `find_items(iteration="<iteration>", limit=200)`.
  On a board whose `naming.iteration` is `YYYYMM`, a month is that
  month's iteration: December 2026 is `202612`.
- **A state or a label.** Call `find_items(state="<state>", limit=200)` or
  `find_items(label="<label>", limit=200)`, with `iteration` too when the
  request names one.
- **An epic's children.** Read the epic's iteration as above and keep the
  items whose `parent.id` is the epic's `id`. The epic itself is part of
  the set only when the request names it.
- **Items named by key.** Read each with `get_item(ref="<key>")`. Don't
  probe the gaps between key numbers. A missing key is an item that no
  longer exists, and repeated misses can make the tracker pause every
  call for a while.

If exactly the limit comes back, the set may be cut short. Read again
with a larger limit or a narrower filter. If your host shortens a long
result, narrow the filter and read the set in parts.

Then sort what you read:

- **Already there:** an item that already has the new value. Leave it
  out, and say so.
- **Finished:** an item that is `done` or `cancelled`. Leave it as it is
  unless the request names it. Moving finished work back is almost never
  what was meant.
- **On a calendar board,** an item on the target day from the same
  template is worth a mention when a date moves. Flag it, and let the PM
  decide.

## 3. Show the change and wait for one yes

Show:

- The board, by name.
- The one change: the field and its new value.
- Each item in the set, by key and title, with the value it has now.
- What is left out, and why: already there, finished, or outside the
  filter.
- How many items change.

Wait for one clear yes before any write. If the PM changes the set or
the value, read again as needed and show it again. The board's `confirm`
mode applies to filing items, not to this: always wait.

## 4. Change

For each item, call `update_item(ref="<key>", state="<state>")`, or the
same call with the field the request names instead: `target_date`,
`start_date`, `feature` or `fields`. Send only what changes. When the
request changes two fields, such as a state and a date, send both in the
one call per item.

`labels` and `assignees` replace an item's whole set. To add or remove
one, read the item with `get_item(ref="<key>")` just before its update
and send its full new list.

Some hosts take one call at a time for these tools. If a batch of calls
is refused, send them one by one.

**If a write fails:**
- **Rate limit, edge wall, or tracker unreachable:** wait as the message
  says, then retry the same call.
- **Anything else:** stop, pass the message on, and say which items
  changed and which did not. Running this skill again is safe: the items
  that changed are then already there.

## 5. Check

Read the set again with the filter from step 2 and compare each item's
value with what was shown. Judge iteration membership only by
`find_items(iteration="<iteration>", limit=200)`. A reply to
`update_item`, or a read by key, may show `iteration` as null for an
item that is in one (Plane does), so a null there isn't a lost item.
Don't stop a batch over it.

## 6. Report back

- Give the keys that changed, and from what to what.
- Name the items you left out, and why.
- Say where the check differs from what was shown, or that it matches.
