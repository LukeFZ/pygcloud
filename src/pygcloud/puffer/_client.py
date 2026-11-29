from types import TracebackType
from typing import Literal, Self
from contextlib import AbstractAsyncContextManager

from ..uap import UAPConnection, UAPSpecifyIdRouteInfo
from ..util import Counter, Version
from .._proto.trpc.dmp.PufferUpdateService import (
    UpdateType,
    PufferReqCmd,
    UpdateCommInfo,
    ClientAuthInfo,
    PufferUpdateReq,
    PufferUpdateRsp,
    VersionAttr,
)


class PufferClient(AbstractAsyncContextManager):
    _DEFAULT_PORT = 8085
    _DEFAULT_ROUTE_INFO = UAPSpecifyIdRouteInfo(11, 1)

    _uap: UAPConnection
    _game_id: int
    _channel_id: int
    _dolphin_channel_id: int

    _current_seq: Counter

    def __init__(
        self,
        url: str,
        game_id: int,
        channel_id: int,
        dolphin_channel_id: int,
        port: int = _DEFAULT_PORT,
        route_info: UAPSpecifyIdRouteInfo = _DEFAULT_ROUTE_INFO,
    ):
        self._uap = UAPConnection(url, port, game_id)
        self._game_id = game_id
        self._channel_id = channel_id
        self._dolphin_channel_id = dolphin_channel_id
        self._route_info = route_info

        self._current_seq = Counter()

    async def __aenter__(self) -> Self:
        await self._uap.__aenter__()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool | None:
        await self._uap.__aexit__(exc_type, exc_value, traceback)

    @classmethod
    def from_gcloud_url(
        cls, url: str, channel_id: int, dolphin_channel_id: int
    ) -> Self:
        # url: download.121602983-1-1.gcloudsvcs.com
        _, game_id_info, _ = url.split(".", 2)
        game_id, service_id, unit_id = [int(x) for x in game_id_info.split("-")]
        return cls(
            url,
            game_id,
            channel_id,
            dolphin_channel_id,
            route_info=UAPSpecifyIdRouteInfo(service_id, unit_id),
        )

    async def _request_version_update(self, payload: PufferUpdateReq):
        resp = await self._uap.invoke_command(
            self._route_info, PufferReqCmd.kMethodPufferUpdateReq, bytes(payload)
        )

        return PufferUpdateRsp.parse(resp)

    async def request_update(
        self,
        version: Version,
        dolphin_app_version: Version,
        dolphin_res_version: Version,
        type: Literal["seperate", "app", "res"] = "app",
    ) -> PufferUpdateRsp:
        req = PufferUpdateReq(
            UpdateCommInfo(
                seq=self._current_seq.get_next(),
                gameid=self._game_id,
                product_id=self._channel_id,
                resource_key="",
                business_data="",
                update_type={
                    "seperate": UpdateType.kSeparateRes,
                    "app": UpdateType.kRes4DolphinApp,
                    "res": UpdateType.kRes4DolphinRes,
                }[type],
                dolphin_product_id=self._dolphin_channel_id,
                dolphin_app_version=dolphin_app_version.to_u64(),
                dolphin_res_version=dolphin_res_version.to_u64(),
            ),
            desc="",
            version=version.to_u64(),
            version_attr=VersionAttr(normal=True),
            gray_info=None,
            auth_info=ClientAuthInfo(user_id=""),
        )

        return await self._request_version_update(req)
