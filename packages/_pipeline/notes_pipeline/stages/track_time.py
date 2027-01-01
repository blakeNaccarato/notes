import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full")

with app.setup:
    from datetime import UTC, datetime, timedelta
    from json import dumps, loads
    from os import environ
    from pathlib import Path
    from re import MULTILINE, sub
    from time import sleep
    from typing import Annotated

    import marimo as mo
    from dotenv import load_dotenv
    from pandas import col
    from pydantic import BaseModel, Field
    from yaml import safe_load

    from notes.markdown import MD, get_frontmatter
    from notes.mo import disp
    from notes.tasks import get_tasks
    from notes.times import get_now
    from notes_pipeline.data import get_data
    from toggl.client import Toggl
    from toggl.models.timeentry_payload import TimeentryPayload

    INTERVAL = 6
    """Refresh interval in minutes."""
    CREATED_WITH = "api"
    USED_COLS = ["status", "text", "tags", "id", "done"]
    UNUSED_COLS = [
        "path",
        "line",
        "deps",
        "task",
        "priority",
        "recurs",
        "created",
        "starts",
        "scheduled",
        "due",
        "cancelled",
        "after",
        "last_seen",
        "entry",
        "day",
        "last_planned",
        "new_priority",
    ]
    load_dotenv()
    data = get_data(Path.cwd())
    refresh = mo.ui.refresh(default_interval=f"{INTERVAL} min")
    toggl = Toggl(environ["TOGGL_TOKEN"])
    _now = get_now()
    delta = timedelta(
        minutes=(INTERVAL - (_now.minute + 1) % 6), seconds=60 - _now.second
    )
    get_tasks(data)  # Attempt to get tasks ahead of time to open Obsidian if needed
    sleep(delta.total_seconds())

    disp(
        mo.md("# Track time"),
        f"Tracking started {(_now + delta).astimezone().isoformat(timespec='minutes')}",
        mo.json(data),
    )


@app.function
def utc_string(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


@app.function
def set_rewards(path: Path, value: int):
    # sourcery skip: simplify-division
    text = path.read_text(encoding="utf-8")
    for k, v in {
        "rewards": value,
        "reward_hours": int(value / 120),
        "reward_minutes": int((value % 120) / 2),
    }.items():
        text = sub(
            pattern=rf"^{k}: \d+$", repl=f"{k}: {v}", string=text, flags=MULTILINE
        )
    path.write_text(encoding="utf-8", data=text)


@app.class_definition
class Rewards(BaseModel):
    count: Annotated[int, Field(alias="rewards")]
    bonus_rewards: Annotated[int, Field(alias="bonus_rewards")]
    earning_ratio: Annotated[int, Field(alias="reward_earning_ratio")]


@app.function
def get_plan_frontmatter(path: Path):
    return safe_load(
        get_frontmatter(MD.parse(path.read_text(encoding="utf-8"))).content
    )


@app.cell
def _():
    now = get_now()
    tasks = get_tasks(data)[USED_COLS][~col("tags").str.contains(r"#hide")]
    disp(
        mo.md("## Tasks"),
        refresh,
        mo.md(f"Last refresh: {now.astimezone().isoformat(timespec='seconds')}"),
        tasks,
    )
    return now, tasks


@app.cell
def _(tasks):
    doing = tasks.loc[
        col("status").isin({"/", "d"}) & ~col("tags").str.contains(r"#hide")
    ]
    disp(mo.md("## Doing"), doing)
    return (doing,)


@app.cell
def _(doing, now, tasks):
    plan_path = data["personal"] / "__plan/___plan.md"
    done_path = data["root"] / "done.json"
    today = now.astimezone().date()
    rewards = Rewards(**get_plan_frontmatter(plan_path))
    tasks_done_in_interval = len(
        set(
            done := (
                tasks[
                    col("id").notna()
                    & col("done").notna()
                    & (col("done").dt.year > 1)
                    & (col("done").dt.year < 9_999)
                ][col("done").dt.date == today]["id"]
                .sort_values()
                .tolist()
            )
        )
        - set(loads(done_path.read_text(encoding="utf-8")).get(today.isoformat()) or [])
    )
    rewards_during_interval = rewards.bonus_rewards * tasks_done_in_interval + (
        0
        if doing["tags"].str.contains("#break").any() or doing.empty
        else -2 * INTERVAL
        if doing["tags"].str.contains("#reward").any()
        else int(2 * INTERVAL / rewards.earning_ratio)
    )
    done_path.write_text(encoding="utf-8", data=dumps({today.isoformat(): done}))
    set_rewards(plan_path, rewards.count + rewards_during_interval)
    disp(mo.md("## Rewards"), mo.md(f"{rewards_during_interval = }"))
    return


@app.cell
def _():
    profile = toggl.me.get_me_sync()
    workspace_id = profile.default_workspace_id
    if not workspace_id:
        raise ValueError("No workspace")
    disp(mo.md("## Profile"), profile.to_dict())
    return (workspace_id,)


@app.cell
def _(doing, now, workspace_id):
    output = mo.md("No changes")
    current_time_entry = toggl.time_entries.get_current_time_entry_sync()
    description = doing["id"].str.cat(sep=", ")
    if current_time_entry and not description:
        output = mo.md("Stopped task")
        if not current_time_entry.id:
            raise ValueError("Current time entry has no ID")
        toggl.time_entries.patch_workspace_stop_time_entry_handler_sync(
            workspace_id, current_time_entry.id
        )
    if (
        current_time_entry
        and description
        and description != current_time_entry.description
    ) or (not current_time_entry and description):
        output = mo.md("Changed task")
        toggl.time_entries.post_workspace_time_entries_sync(
            workspace_id=workspace_id,
            workspace_time_entry_post=TimeentryPayload(
                created_with=CREATED_WITH,
                workspace_id=workspace_id,
                description=description,
                start=utc_string(now),
                duration=-1,
            ),
        )
    disp(mo.md("## Time tracking"), output)
    return


if __name__ == "__main__":
    app.run()
