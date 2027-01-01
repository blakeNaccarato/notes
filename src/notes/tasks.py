"""Tasks."""

from collections.abc import Generator, Iterable
from contextlib import contextmanager
from datetime import date, datetime
from io import StringIO
from json import loads
from pathlib import Path
from re import sub
from subprocess import CalledProcessError, Popen, run
from typing import Any

from pandas import CategoricalDtype, DataFrame, NaT, Series, col, read_csv, to_timedelta
from stamina import retry

from notes.times import current_tz, get_now


def get_days(priority: Series, days: dict[str, str]) -> Series:
    day_ = priority.astype(str)
    for day, priority_ in days.items():
        day_ = day_.replace(priority_, day)
    return day_.astype(CategoricalDtype(ordered=True, categories=list(days)))


def extract_task_data(df: DataFrame, priorities: Iterable[str]) -> DataFrame:
    sym = rf"🆔⛔{''.join(priorities)}🔁➕🛫⏳📅❌✅🏁"  # ruff: ignore[ambiguous-unicode-character-string]
    return df.assign(
        **df["text"].str.extract(
            "".join([
                r"^\s*(?:>\s*)?-\s*\[[^\]]\]",  # Markdown-style checkbox
                r"\s*(?P<tags>(?:#\w+\s)*)",
                rf"(?P<task>[^{sym}]+)",
                r"(?=.*🆔\s*(?P<id>[^\s]*))?",
                r"(?=.*⛔\s*(?P<deps>[^\s]*))?",
                rf"(?=.*(?P<priority>[{''.join(priorities)}]))?",
                rf"(?=.*🔁\s*(?P<recurs>[^\{sym}]*))?",
                r"(?=.*➕\s*(?P<created>[^\s]*))?",  # ruff: ignore[ambiguous-unicode-character-string]
                r"(?=.*🛫\s*(?P<starts>[^\s]*))?",
                r"(?=.*⏳\s*(?P<scheduled>[^\s]*))?",
                r"(?=.*📅\s*(?P<due>[^\s]*))?",
                r"(?=.*❌\s*(?P<cancelled>[^\s]*))?",
                r"(?=.*✅\s*(?P<done>[^\s]*))?",
                r"(?=.*🏁\s*(?P<after>[^\s]*))?",
                r".*$",
            ])
        )
    )


def compute_last_planned(df: DataFrame) -> Series:
    return df["last_seen"] + to_timedelta(  # ty: ignore[unsound-return]
        df["day"]
        .map({
            "Monday": 0,
            "Tuesday – Thursday": 1,  # ruff: ignore[ambiguous-unicode-character-string],
            "Friday": 4,
            "Saturday": 5,
            "Sunday": 6,
        })
        .sub(df["last_seen"].dt.weekday)
        .add(7)
        .mod(7)
        .replace(0, 7)
        .fillna(NaT),
        unit="D",
    )


class NoObsidianError(CalledProcessError):
    pass


class NoTasksError(Exception):
    pass


@retry(on=(NoObsidianError, NoTasksError))
def get_tasks_csv() -> str:
    try:
        if not (
            result := run(
                args=["Obsidian.com", "tasks", "format=csv"],  # ruff: ignore[start-process-with-partial-path]
                capture_output=True,
                check=True,
                encoding="utf-8",
            ).stdout.strip()
        ) or result.startswith('Error: Command "tasks" not found.'):
            raise NoTasksError("No tasks")
    except CalledProcessError as err:
        if (
            err.stderr
            == "The CLI is unable to find Obsidian. Please make sure Obsidian is running and try again.\n"
        ):
            Popen(args=["obsidian.exe"])  # ruff: ignore[start-process-with-partial-path]
            raise NoObsidianError(
                returncode=err.returncode,
                cmd=err.cmd,
                output=err.output,
                stderr=err.stderr,
            ) from err
    return result


def get_tasks(data: dict[str, Path]) -> DataFrame:
    last_seen: dict[str, datetime] = {
        k: datetime.fromisoformat(v)
        for k, v in loads(data["seen_plans"].read_text(encoding="utf-8")).items()
    }
    priorities = ["", "🔺", "⏫", "🔼", "🔽", "⏬"]
    days = dict(
        zip(
            [
                "This week",
                "Friday",
                "Saturday",
                "Sunday",
                "Monday",
                "Tuesday – Thursday",  # ruff: ignore[ambiguous-unicode-character-string]
            ],
            priorities,
            strict=True,
        )
    )
    return DataFrame(
        columns=[
            "status",
            "text",
            "path",
            "line",
            "tags",
            "task",
            "id",
            "deps",
            "priority",
            "recurs",
            "created",
            "starts",
            "scheduled",
            "due",
            "cancelled",
            "done",
            "after",
            "last_seen",
            "entry",
            "day",
            "last_planned",
            "new_priority",
        ],
        data=read_csv(
            StringIO(get_tasks_csv()),
            header=None,
            names=["status", "text", "path", "line"],
        )
        .pipe(extract_task_data, priorities)
        .loc[~col("path").str.contains("_Ω")]
        .assign(**{
            "task": col("task")
            .str.replace(r"\[([^\]]+)\]\([^)]*\)", r"\1", regex=True)
            .str.replace(r"\s{2,}", " ", regex=True)
            .str.strip(),
            "entry": "[" + col("task") + "](" + col("path") + ")",
            "created": col("created").astype("datetime64[s, UTC]"),
            "starts": col("starts").astype("datetime64[s, UTC]"),
            "scheduled": col("scheduled").astype("datetime64[s, UTC]"),
            "due": col("due").astype("datetime64[s, UTC]"),
            "cancelled": col("cancelled")
            .where((col("status") != "-") | col("cancelled").notna(), date.min)
            .astype("datetime64[s, UTC]"),
            "done": col("done")
            .where((col("status") != "x") | col("done").notna(), date.min)
            .astype("datetime64[s, UTC]"),
            "priority": col("priority")
            .fillna("")
            .astype(CategoricalDtype(ordered=True, categories=priorities)),
            "day": col("priority").pipe(get_days, days),
            "last_seen": lambda df: (
                df["id"]
                .map(last_seen)
                .fillna(get_now())
                .astype("datetime64[s, UTC]")
                .dt.tz_convert(current_tz)
                .dt.normalize()
            ),
            "last_planned": lambda df: df.pipe(compute_last_planned),
            "new_priority": col("priority").where(col("last_planned") > get_now(), ""),
        }),
    )


def get_parent(row: Series, data: dict[str, Path]) -> str:
    task = row.to_dict()
    return next(
        (
            line[2:-1]
            for line in get_lines(data["personal"] / task["path"])[
                get_task_line(task) : 0 : -1
            ]
            if line.startswith("-")
        ),
        "",
    )


def demote_task(row: Series, data: dict[str, Path]) -> Series:
    update_task(
        task=(task := row.to_dict()),
        data=data,
        pattern=rf"- \[{task['status']}\]",
        repl="- #task",
    )
    return row


def dereference_task(row: Series, data: dict[str, Path]) -> Series:
    update_task(task=row.to_dict(), data=data, pattern=r"🆔.+$")
    return row


def reprioritize_task(row: Series, data: dict[str, Path]) -> Series:
    update_task(
        task=(task := row.to_dict()),
        data=data,
        pattern=rf"\s+{task['priority']}",
        repl=task["new_priority"],
    )
    return row


def update_task(
    task: dict[str, Any], data: dict[str, Path], pattern: str, repl: str = ""
):
    task_line = get_task_line(task)
    with update_lines(data["personal"] / task["path"]) as lines:
        lines[task_line] = sub(pattern=pattern, repl=repl, string=lines[task_line])


def get_task_line(task: dict[str, Any]):
    """Get zero-indexed task line suitable for slicing e.g. text.splitlines()."""
    return task["line"] - 1


@contextmanager
def update_lines(path: Path) -> Generator[list[str]]:
    """Update lines of a file."""
    lines = get_lines(path)
    yield lines  # ruff: ignore[fallible-context-manager] # NB: We don't want to unconditionally write back to the file
    path.write_text(encoding="utf-8", data="".join(lines))


def get_lines(path: Path) -> list[str]:
    """Get lines of a file."""
    return path.read_text(encoding="utf-8").splitlines(True)
