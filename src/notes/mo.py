"""Marimo utilities."""

from itertools import chain
from typing import Any

from marimo import Html, hstack, ui, vstack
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
