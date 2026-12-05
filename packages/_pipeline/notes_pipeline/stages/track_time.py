import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full")

with app.setup:
    from pathlib import Path

    import marimo as mo

    from notes.mo import disp, tables
    from notes.tasks import get_tasks
    from notes_pipeline.data import get_data

    data = get_data(Path.cwd())
    mo.vstack(items=[mo.md("# Track time"), mo.json(data)])


@app.cell
def _():
    disp(mo.md("## Config"))
    return


@app.cell
def _():
    tasks = get_tasks(data)
    disp(mo.md("## Tasks"), *tables(tasks=tasks))
    return


if __name__ == "__main__":
    app.run()
