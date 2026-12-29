"""Marimo utilities."""

import socket
import time
import webbrowser
from contextlib import suppress
from importlib.resources import as_file, files
from itertools import chain
from os import _exit
from threading import Thread
from typing import Any

import uvicorn
from marimo import Html, create_asgi_app, hstack, ui, vstack
from marimo._output.mime import MIME
from marimo._plugins.core.web_component import JSONType
from marimo._plugins.ui._core.ui_element import UIElement
from marimo._plugins.ui._impl.tables.table_manager import TableCell
from marimo._plugins.ui._impl.utils.dataframe import ListOrTuple
from narwhals._native import IntoDataFrame, IntoLazyFrame


def tables(
    **kwds: ListOrTuple[str | int | float | bool | MIME | None]
    | ListOrTuple[dict[str, JSONType]]
    | dict[str, ListOrTuple[JSONType]]
    | list[dict[str, Any]]
    | dict[str, list[Any]]
    | IntoDataFrame
    | IntoLazyFrame,
) -> list[
    UIElement[
        list[str] | list[int] | list[dict[str, Any]],
        list[JSONType] | IntoDataFrame | list[TableCell],
    ]
]:
    return [ui.table(label=label, data=data) for label, data in kwds.items()]


def items(**kwds: Any) -> list[Any]:
    return list(
        chain.from_iterable(
            [
                Html(
                    f'<span style="font-family: var(--marimo-text-font); font-size: 1.06rem">{key}</span>'
                ),
                value,
            ]
            for key, value in kwds.items()
        )
    )


def disp(*args: Any) -> Html:
    return vstack(items=args)


def disp_row(*args: Any) -> Html:
    return hstack(items=args, justify="start")


def run(module: str):
    module_path = module.split(".")
    with (
        as_file(
            files((module_path)[0]).joinpath(
                *module_path[1:-1], f"{module_path[-1]}.py"
            )
        ) as path,
        as_file(
            files(module_path[0]).joinpath(*module_path[1:], "__main__.py")
        ) as main_path,
    ):
        app = (
            create_asgi_app(quiet=False, include_code=False)
            .with_app(path="/", root=str(path if path.exists() else main_path))
            .build()
        )
        host = "127.0.0.1"
        with socket.socket() as listener:
            listener.bind((host, 0))
            port = listener.getsockname()[1]
        server = uvicorn.Server(
            uvicorn.Config(
                app, host=host, port=port, log_level="info", access_log=False
            )
        )

        def open_browser_when_ready() -> None:
            while not server.started and not server.should_exit:
                time.sleep(0.05)

            if server.started:
                webbrowser.open(f"http://{host}:{port}/")

        Thread(target=open_browser_when_ready, daemon=True).start()
        with suppress(KeyboardInterrupt):
            server.run()
    _exit(0)
