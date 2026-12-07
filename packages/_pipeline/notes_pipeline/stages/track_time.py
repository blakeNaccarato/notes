import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full")

with app.setup:
    from datetime import UTC, datetime
    from json import dumps, loads
    from os import environ
    from pathlib import Path
    from re import MULTILINE, sub

    import marimo as mo
    from dotenv import load_dotenv
    from pandas import col
    from yaml import safe_load

    from notes.markdown import MD, get_frontmatter
    from notes.mo import disp
    from notes.tasks import get_tasks
    from notes.times import get_now
    from notes_pipeline.data import get_data
    from toggl.client import Toggl
    from toggl.models.timeentry_payload import TimeentryPayload

    INTERVAL = "10 min"
    CREATED_WITH = "api"

    load_dotenv()

    data = get_data(Path.cwd())
    refresh = mo.ui.refresh(default_interval=INTERVAL)
    toggl = Toggl(environ["TOGGL_TOKEN"])
    disp(mo.md("# Track time"), mo.json(data))


@app.function
def utc_string(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


@app.function
def update_rewards(path: Path, count: int = 0):
    text = path.read_text(encoding="utf-8")
    if (
        rewards := safe_load(get_frontmatter(MD.parse(text)).content).get("rewards")
    ) is None:
        raise ValueError("No rewards")
    path.write_text(
        encoding="utf-8",
        data=sub(
            pattern=rf"^rewards: {rewards}",
            repl=f"rewards: {rewards + count}",
            string=text,
            flags=MULTILINE,
        ),
    )


@app.cell
def _():
    now = get_now()
    tasks = get_tasks(data)[["text", "tags", "status", "id", "done"]][
        ~col("tags").str.contains(r"#hide")
    ]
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
    today = now.astimezone().date()
    done_path = data["root"] / "done.json"
    rewards = 3 * len(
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
    ) + (
        0
        if doing["tags"].str.contains("#break").any() or doing.empty
        else -5
        if doing["tags"].str.contains("#reward").any()
        else 1
    )
    done_path.write_text(encoding="utf-8", data=dumps({today.isoformat(): done}))
    update_rewards(data["personal"] / "__plan/___plan.md", rewards)
    disp(mo.md("## Rewards"), mo.md(f"{rewards = }"))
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
    current_time_entry = toggl.time_entries.get_current_time_entry_sync()
    description = doing["id"].str.cat(sep=", ")
    if current_time_entry and current_time_entry.description == description:
        output = [mo.md("No changes")]
    else:
        if current_time_entry and current_time_entry.id:
            toggl.time_entries.patch_workspace_stop_time_entry_handler_sync(
                workspace_id, current_time_entry.id
            )
        if description:
            toggl.time_entries.post_workspace_time_entries_sync(
                workspace_id=workspace_id,
                workspace_time_entry_post=TimeentryPayload(
                    workspace_id=workspace_id,
                    description=description,
                    created_with=CREATED_WITH,
                    start=utc_string(now),
                    duration=-1,
                ),
            )
        output = [
            mo.md(
                f"{current_time_entry.description = }"
                if current_time_entry
                else "No current time entry."
            ),
            mo.md(f"{description = }"),
        ]
    disp(mo.md("## Time tracking"), *output)
    return


if __name__ == "__main__":
    app.run()
