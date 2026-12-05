# Scratch

An old implementation from [`plan_week.py`](/packages/_pipeline/notes_pipeline/stages/plan_week.py).

```Python
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from re import Match, finditer

from more_itertools import only

from notes.serialization import ser_datetime, ser_json
from notes.times import get_now, get_time_today, min_datetime
from notes_pipeline.models.params import PARAMS
from notes_pipeline.stages.sync_plan import render
from notes_pipeline.sync_lists import invoke_obsidian_command


@dataclass
class Plan:
    """A plan item."""

    cutoff: datetime
    destination: str


@dataclass
class Kind:
    """A plan kind."""

    content: str = ""
    match: Match[str] | None = None
    plans: list[str] = field(default_factory=list)


def get_plan(match: Match[str], plans: Iterable[str]) -> str:
    """Get plan string."""
    plans_ = f" ⛔ {','.join(plans)}" if plans else ""  # ty: ignore[truthiness-test-of-iterable]
    return match.expand(rf"[ ] #hide \g<kind>\g<id>{plans_}")


# Render to Markdown and save the times that items were first seen
PARAMS.paths.plan.write_text(encoding="utf-8", data=render(tokens))
PARAMS.paths.seen_plans.write_text(
    encoding="utf-8",
    data=f"{ser_json({k: ser_datetime(v) for k, v in seen.items()})}\n",
)
invoke_obsidian_command("app:reload")


START_OF_DAY = get_time_today(time(0))
PLANS = {
    "Reminders": Plan(min_datetime, ""),
    "Now": Plan(get_now() - timedelta(hours=2), "Today"),
    "Today": Plan(START_OF_DAY, "This week"),
    "This week": Plan(START_OF_DAY - timedelta(days=7), "Reprioritize"),
    "Reprioritize": Plan(min_datetime, ""),
}
PLAN_PAT = r"^-\s\[\s\]\s#hide\s(?P<kind>.+)(?P<id>\s🆔.+?)(?:\s⛔\s(?P<items>.+))?$"
seen: dict[str, datetime] = {}
kinds: dict[str, Kind] = defaultdict(Kind)
for plan in plans:
    if not (match := only(finditer(PLAN_PAT, plan))) or not (
        plan := PLANS.get(match["kind"])
    ):
        continue
    # Check for old items in the plan
    for item in match["items"].split(","):
        if (
            not (
                matches := tasks[tasks.text.str.contains(rf"\s🆔 {item}", na=False)][
                    ["text", "done"]
                ]
            ).empty
            and all(matches.done)
        ):
            continue
        kinds[match["kind"]].match = match
        if not match["items"]:
            continue
        seen_time = last_seen.get(item) or get_now()
        # TODO: Reimplement cutoff
        if seen_time < plan.cutoff:
            # An item seen before the cutoff will be moved, forget that it was seen
            kinds[plan.destination].plans.append(item)
        else:
            # Otherwise the item stays put and the first time it was seen is kept
            kinds[match["kind"]].plans.append(item)
            seen[item] = seen_time
# Update plan items
for kind in kinds.values():
    if not kind.match:
        continue
    kind.content = get_plan(kind.match, kind.plans)
    if not kind.content or not kind.match:
        continue
    if match := only(finditer(PLAN_PAT, kind.content)):
        if match["items"] and match["kind"] == "Now":
            ", ".join([f"🆔 {i}" for i in match["items"].split(",")])
        kind.match = match
kinds
```
