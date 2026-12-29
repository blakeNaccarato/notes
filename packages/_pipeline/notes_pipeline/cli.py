"""Command-line interface."""

from cappa.base import command
from cappa.subcommand import Subcommands
from pydantic import BaseModel

from notes.mo import run
from pipeline_helper.sync_dvc import SyncDvc

stages = "notes_pipeline.stages"


@command
class PlanWeek(BaseModel):
    """Plan week."""

    def __call__(self):
        run(f"{stages}.plan_week")


@command
class TrackTime(BaseModel):
    """Track time."""

    def __call__(self):
        run(f"{stages}.track_time")


@command(name="notes-pipeline")
class Pipeline:
    """Run a pipeline stage."""

    commands: Subcommands[TrackTime | PlanWeek | SyncDvc]
