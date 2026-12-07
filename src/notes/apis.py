"""APIs."""

from dataclasses import InitVar, dataclass, field
from os import environ
from typing import Self

from dotenv import load_dotenv

from toggl import Configuration
from toggl.api import me_api, time_entries_api
from toggl.api_client import ApiClient
from toggl.models.github_com_toggl_toggl_api_internal_models_time_entry import (
    GithubComTogglTogglApiInternalModelsTimeEntry,
)
from toggl.models.related_user_with_related import RelatedUserWithRelated
from toggl.models.timeentry_payload import TimeentryPayload


@dataclass
class Toggl:
    config: InitVar[Configuration]
    me: MeApi = field(init=False)
    time_entries: TimeEntriesApi = field(init=False)

    def __post_init__(self, config: Configuration):
        client = ApiClient(config)
        self.time_entries = TimeEntriesApi(client)
        self.me = MeApi(client)

    @classmethod
    def get(cls) -> Self:
        load_dotenv()
        config = Configuration()
        config.host = "https://api.track.toggl.com/api/v9"
        config.username = environ["TOGGL_TOKEN"]
        config.password = "api_token"  # ruff: ignore[hardcoded-password-string]
        return cls(config)


@dataclass
class MeApi:
    client: InitVar[ApiClient]
    api: me_api.MeApi = field(init=False)

    def __post_init__(self, client: ApiClient):
        self.api = me_api.MeApi(client)
        self.api.get_me()

    def get_me(self) -> RelatedUserWithRelated:
        return self.api.get_me(async_req=False)  # ty: ignore[unsound-return]


@dataclass
class TimeEntriesApi:
    client: InitVar[ApiClient]
    api: time_entries_api.TimeEntriesApi = field(init=False)

    def __post_init__(self, client: ApiClient):
        self.api = time_entries_api.TimeEntriesApi(client)

    def get_current_time_entry(
        self,
    ) -> GithubComTogglTogglApiInternalModelsTimeEntry | None:
        return self.api.get_current_time_entry(async_req=False)  # ty: ignore[unsound-return]

    def patch_workspace_stop_time_entry_handler(
        self, workspace_id: int, time_entry_id: int
    ) -> GithubComTogglTogglApiInternalModelsTimeEntry:
        return self.api.patch_workspace_stop_time_entry_handler(  # ty: ignore[unsound-return]
            workspace_id=workspace_id, time_entry_id=time_entry_id
        )

    def post_workspace_time_entries(
        self, time_entry_payload: TimeentryPayload, workspace_id: int
    ) -> GithubComTogglTogglApiInternalModelsTimeEntry:
        return self.api.post_workspace_time_entries(  # ty: ignore[unsound-return]
            body=time_entry_payload, workspace_id=workspace_id, async_req=False
        )
