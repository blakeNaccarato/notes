import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full")

with app.setup:
    import os
    from datetime import UTC, datetime
    from pathlib import Path

    import marimo as mo
    from dotenv import load_dotenv
    from pandas import col
    from toggl import Configuration
    from toggl.api.me_api import MeApi
    from toggl.api.time_entries_api import TimeEntriesApi
    from toggl.api_client import ApiClient
    from toggl.models.timeentry_payload import TimeentryPayload

    from notes.mo import disp
    from notes.tasks import get_tasks
    from notes_pipeline.data import get_data

    INTERVAL = "10 min"
    CREATED_WITH = "api"

    load_dotenv()
    config = Configuration()
    config.host = "https://api.track.toggl.com/api/v9"
    config.username = os.environ["TOGGL_TOKEN"]
    config.password = "api_token"  # ruff: ignore[hardcoded-password-string]
    client = ApiClient(config)  # Create it after setting credentials
    api = TimeEntriesApi(client)
    data = get_data(Path.cwd())
    refresh = mo.ui.refresh(default_interval=INTERVAL)
    profile = MeApi(client).get_me()
    workspace_id = profile.default_workspace_id

    disp(mo.md("# Track time"), mo.json(data), profile.to_dict())


@app.function
def utc_string(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


@app.cell
def _():
    if current_time_entry := api.get_current_time_entry():
        api.patch_workspace_stop_time_entry_handler(workspace_id, current_time_entry.id)
    if doing := (
        get_tasks(data)
        .loc[col("status").isin({"/", "d"}) & ~col("tags").str.contains(r"hide")]["id"]
        .str.cat(sep=", ")
    ):
        running_entry = api.post_workspace_time_entries(
            TimeentryPayload(
                workspace_id=workspace_id,
                description=doing,
                created_with=CREATED_WITH,
                start=utc_string(datetime.now(UTC)),
                duration=-1,
            ),
            workspace_id,
        )
    disp(refresh, doing)
    return


if __name__ == "__main__":
    app.run()
