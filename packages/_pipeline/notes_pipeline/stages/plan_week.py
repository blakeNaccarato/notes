import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full")

with app.setup:
    from functools import reduce
    from json import dumps
    from operator import add
    from pathlib import Path
    from textwrap import dedent

    import marimo as mo
    from more_itertools import one
    from pandas import DateOffset, Timestamp, col

    from notes.mo import disp, disp_row, items, tables
    from notes.tasks import (
        demote_task,
        dereference_task,
        get_parent,
        get_tasks,
        reprioritize_task,
    )
    from notes.times import get_now
    from notes_pipeline.data import get_data

    USED_COLS = [
        "status",
        "text",
        "path",
        "line",
        "tags",
        "id",
        "deps",
        "priority",
        "cancelled",
        "done",
        "entry",
        "day",
        "new_priority",
    ]
    UNUSED_COLS = [
        "task",
        "recurs",
        "created",
        "starts",
        "scheduled",
        "due",
        "after",
        "last_seen",
        "last_planned",
    ]

    refresh = mo.ui.refresh()
    data = get_data(Path.cwd())
    disp(mo.md("# Plan week"), mo.json(data))


@app.cell
def _():
    default_task_edit_limit = mo.ui.number(
        label="Default task edit limit: ", value=10, start=0, step=1
    )
    return (default_task_edit_limit,)


@app.cell
def _(default_task_edit_limit):
    disp(mo.md("## Config"), default_task_edit_limit)
    return


@app.cell
def _():
    tasks = get_tasks(data)[USED_COLS]
    disp(disp_row(refresh, mo.md("## Tasks")), *tables(tasks=tasks))
    return (tasks,)


@app.cell
def _(default_task_edit_limit, tasks):
    is_referenced = col("id").isin(
        set(tasks["deps"].dropna().str.split(",").explode().tolist())
    )
    unreferenced_tasks = tasks[col("id").notna() & ~is_referenced]
    number_of_tasks_to_dereference = mo.ui.number(
        label="Tasks to dereference: ",
        value=default_task_edit_limit.value,
        start=-1,
        step=1,
        stop=100,
    )
    return number_of_tasks_to_dereference, unreferenced_tasks


@app.cell
def _(number_of_tasks_to_dereference, unreferenced_tasks):
    tasks_to_dereference = (
        unreferenced_tasks.head(number_of_tasks_to_dereference.value)
        if number_of_tasks_to_dereference.value
        else unreferenced_tasks
    )
    dereference_tasks = mo.ui.button(
        disabled=True,  # TODO: Don't de-reference tasks until we know whether they're referenced in time tracking logs, or in log list entries in Obsidian notes
        label="Dereference",
        kind="danger",
        on_click=lambda _value: tasks_to_dereference.apply(
            dereference_task, axis="columns"
        ),
    )
    return dereference_tasks, tasks_to_dereference


@app.cell
def _(
    dereference_tasks,
    number_of_tasks_to_dereference,
    tasks_to_dereference,
    unreferenced_tasks,
):
    disp(
        disp_row(refresh, mo.md("## Tasks to dereference")),
        disp_row(number_of_tasks_to_dereference, dereference_tasks),
        *tables(
            tasks_to_dereference=tasks_to_dereference,
            unreferenced_tasks=unreferenced_tasks,
        ),
    )
    return


@app.cell
def _(default_task_edit_limit, tasks):
    DEMOTE_TASKS_DONE_LATER_THAN_MONTHS_AGO = 3
    planned_meta_task = tasks[(col("id") == "zzzzzz")]
    reprioritize_meta_task = tasks[(col("id") == "xxxxxx")]
    is_planned = col("id").isin(one(planned_meta_task["deps"].str.split(",")))
    do_reprioritize = col("id").isin(one(reprioritize_meta_task["deps"].str.split(",")))
    is_active = col("cancelled").isna() & col("done").isna()
    demotable_tasks = tasks[
        col("deps").isna()
        & col("id").isna()
        & col("done").notna()
        & ~is_planned
        & ~do_reprioritize
        & (
            col("done")
            < (
                Timestamp.today().normalize()
                - DateOffset(months=DEMOTE_TASKS_DONE_LATER_THAN_MONTHS_AGO)
            ).tz_localize("UTC")
        )
    ].sort_values("done")
    number_of_tasks_to_demote = mo.ui.number(
        label="Tasks to demote: ",
        value=default_task_edit_limit.value,
        start=-1,
        step=1,
        stop=100,
    )
    return (
        demotable_tasks,
        do_reprioritize,
        is_active,
        is_planned,
        number_of_tasks_to_demote,
    )


@app.cell
def _(demotable_tasks, number_of_tasks_to_demote):
    tasks_to_demote = (
        demotable_tasks.head(number_of_tasks_to_demote.value)
        if number_of_tasks_to_demote.value
        else demotable_tasks
    )
    demote_tasks = mo.ui.button(
        label="Demote",
        kind="danger",
        on_click=lambda _value: tasks_to_demote.apply(demote_task, axis="columns"),
    )
    return demote_tasks, tasks_to_demote


@app.cell
def _(demotable_tasks, demote_tasks, number_of_tasks_to_demote, tasks_to_demote):
    disp(
        disp_row(refresh, mo.md("## Tasks to demote")),
        disp_row(number_of_tasks_to_demote, demote_tasks),
        *tables(tasks_to_demote=tasks_to_demote, demotable_tasks=demotable_tasks),
    )
    return


@app.cell
def _(do_reprioritize, is_active, is_planned, tasks):
    plans = tasks.sort_values("day", na_position="first")
    inactive_plans = plans[~is_active & (is_planned | do_reprioritize)]
    active_plans = plans[is_active & is_planned]
    reprioritize = tasks[is_active & do_reprioritize]
    disp(
        disp_row(refresh, mo.md("## Inactive plans")),
        mo.md(
            "No inactive plans"
            if inactive_plans.empty
            else dedent(f"""
        Regular expression to strip inactive plans from `__plan/plans.md`. **NOTE: Fix any double-commas after manually find/replace!**:

        {inactive_plans.id.str.cat(sep=",|")}
    """)
        ),
        *tables(
            inactive_plans=inactive_plans,
            active_plans=active_plans,
            reprioritize=reprioritize,
        ),
    )
    return active_plans, plans


@app.cell
def _(active_plans, is_active, tasks):
    eternal_active_plans = active_plans[
        col("status").isin(["A", "d"])
        & ~col("path").str.startswith("__plan")
        & ~col("path").str.startswith("_Ω")
        & ~col("path").str.startswith("_templater-scripts")
    ]
    if eternal_active_plans.empty:
        related_tasks = eternal_active_plans
    else:
        related_tasks = tasks.merge(
            eternal_active_plans[["path", "id"]].rename(columns={"id": "related_id"}),
            on="path",
            how="left",
            validate="many_to_one",
        )[col("related_id").notna() & (col("id") != col("related_id"))].assign(**{
            "related_id": col("id").where(col("id") == "", col("related_id")),
            "parent": lambda df: df.apply(get_parent, data=data, axis="columns"),
            "entry": (
                col("parent")
                + ": "
                + col("entry").fillna("").astype(str)
                + " 🆔 "
                + col("related_id").fillna("").astype(str)
            ).str.strip(),
        })[
            is_active
            & ~col("tags").str.contains(r"#hide")
            & ~col("path").str.startswith("__")
            & ~col("id").isin(active_plans["id"])
        ]
    disp(
        disp_row(refresh, mo.md("## Eternal active plans")),
        *tables(eternal_active_plans=eternal_active_plans, related_tasks=related_tasks),
    )
    return (related_tasks,)


@app.cell
def _(is_planned, plans):
    _planned_no_priority = plans[is_planned & (col("priority") == "")]
    disp(
        disp_row(refresh, mo.md("## Unprioritized")),
        mo.md(
            "Regular expression to strip unprioritized plans from `__plan/plans.md`. **NOTE: Fix trailing commas or `⛔ ` with no IDs after manually find/replace!**:"
        ),
        mo.md(
            "No unprioritized plans"
            if _planned_no_priority.empty
            else _planned_no_priority.id.str.cat(sep=",|")
        ),
        mo.md(
            'IDs to add to the "Reprioritize" meta plan (🆔 xxxxxx) in `__plan/plans.md`.:'
        ),
        mo.md(
            "No unprioritized plans"
            if _planned_no_priority.empty
            else _planned_no_priority.id.str.cat(sep=",")
        ),
        *tables(_planned_no_priority=_planned_no_priority),
    )
    return


@app.cell
def _(active_plans):
    to_reset = active_plans[col("priority") != col("new_priority")]

    def _reset_plans():
        # TODO: Remove entries from "seen_plans" if they were updated here
        data["seen_plans"].write_text(
            dumps(
                active_plans
                .set_index("id")["last_seen"]
                .apply(lambda ts: ts.isoformat())
                .to_dict()
            ),
            encoding="utf-8",
        )
        to_reset.apply(reprioritize_task, axis="columns")

    reset_plans = mo.ui.button(
        label="Reset plans", kind="danger", on_click=lambda _value: _reset_plans()
    )
    return reset_plans, to_reset


@app.cell
def _(reset_plans, to_reset):
    disp(
        disp_row(refresh, mo.md("## To reset")),
        reset_plans,
        mo.Html(
            '<span style="font-family: var(--marimo-text-font); font-size: 1.06rem">to_reset</span>'
        ),
        *tables(to_reset=to_reset),
    )
    return


@app.cell
def _(active_plans, related_tasks):
    # sourcery skip: move-assign-in-block, use-fstring-for-concatenation
    day_plan = """
    - 08
    - 10
    - 12
    - 14
    - 16
    - 18
    - **Plan**"""
    weekday_group_index = {
        4: 0,  # Friday
        5: 1,  # Saturday
        6: 2,  # Sunday
        0: 3,  # Monday
        1: 4,  # Tuesday
        2: 4,  # Wednesday
        3: 4,  # Thursday
    }
    start = weekday_group_index[get_now().weekday()]
    groups = ["Friday", "Saturday", "Sunday", "Monday", "Tuesday – Thursday"]  # ruff: ignore[ambiguous-unicode-character-string]
    ordered_groups = groups[start:] + groups[:start]
    day_plans = {
        day: "" if day == "Tuesday – Thursday" else day_plan  # ruff: ignore[ambiguous-unicode-character-string]
        for day in ordered_groups
    }
    week_plan = (
        """\
    ### <% `Week plan (${tp.obsidian.moment().format(tp.user.getDateFmt())})` %>
    """
        + "".join(
            active_plans[~col("text").str.contains("Ω") & (col("day") != "This week")]
            .set_index("day")[["entry"]]
            .sort_values("entry")
            .groupby("day")
            .agg(
                lambda ser: (
                    f"""
    - **{ser.index.get_level_values("day")[0]}**{day_plans[ser.index.get_level_values("day")[0]]}"""
                    + reduce(
                        add,
                        [
                            f"""
    - {entry}"""
                            for entry in ser
                        ],
                    )
                )
            )
            .reindex(ordered_groups)
            .dropna(subset=["entry"])["entry"]
            .tolist()
        )
        + """
    - **This week**
    """
        + "\n".join(
            active_plans[(col("day") == "This week") & ~col("text").str.contains("Ω")][
                "entry"
            ].apply(lambda ser: "- " + ser)
        )
        +
        # TODO: Task headers for the parent task for each related task
        """
    - **Related**
    """
        + "\n".join(related_tasks["entry"].apply(lambda ser: "- " + ser))
    )
    update_week_plan = mo.ui.button(
        label="Update week plan",
        kind="danger",
        on_click=lambda _value: (data["personal"] / "_Ω/Snip/Week plan.md").write_text(
            encoding="utf-8", data=week_plan
        ),
    )
    return update_week_plan, week_plan


@app.cell
def _(update_week_plan, week_plan):
    disp(
        disp_row(refresh, mo.md("## Weekly plan")),
        update_week_plan,
        *items(week_plan=mo.md(week_plan)),
    )
    return


if __name__ == "__main__":
    app.run()
