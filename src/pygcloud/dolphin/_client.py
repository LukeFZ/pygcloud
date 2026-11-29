from types import TracebackType
from typing import Literal, Self
from contextlib import AbstractAsyncContextManager

from ..uap import UAPConnection, UAPSpecifyIdRouteInfo
from ..util import Counter, Version
from .._proto.trpc.dmp.VersionUpdate import (
    ReqVersionUpdate,
    ResVersionUpdate,
    UpdateCommInfo,
    ClientGrayInfo,
    ProductType,
    RequestCmd,
    UpdateRequestType,
    ClientAuthInfo,
)


class DolphinClient(AbstractAsyncContextManager):
    _DEFAULT_PORT = 8085
    _DEFAULT_ROUTE_INFO = UAPSpecifyIdRouteInfo(1, 1)
    _DEFAULT_VERSION = Version()

    _uap: UAPConnection
    _game_id: int
    _channel_id: int
    _route_info: UAPSpecifyIdRouteInfo

    _current_seq: Counter

    def __init__(
        self,
        url: str,
        game_id: int,
        channel_id: int,
        port: int = _DEFAULT_PORT,
        route_info: UAPSpecifyIdRouteInfo = _DEFAULT_ROUTE_INFO,
    ):
        self._uap = UAPConnection(url, port, game_id)
        self._game_id = game_id
        self._channel_id = channel_id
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
    def from_gcloud_url(cls, url: str, channel_id: int) -> Self:
        # url: download.121602983-1-1.gcloudsvcs.com
        _, game_id_info, _ = url.split(".", 2)
        game_id, service_id, unit_id = [int(x) for x in game_id_info.split("-")]
        return cls(
            url,
            game_id,
            channel_id,
            route_info=UAPSpecifyIdRouteInfo(service_id, unit_id),
        )

    async def _request_version_update(self, payload: ReqVersionUpdate):
        resp = await self._uap.invoke_command(
            self._route_info, RequestCmd.kMethodReqVersionUpdate, bytes(payload)
        )

        return ResVersionUpdate.parse(resp)

    async def request_update(
        self,
        current_apk_version: Version = _DEFAULT_VERSION,
        current_res_version: Version = _DEFAULT_VERSION,
        type: Literal["apk", "res"] = "apk",
    ) -> ResVersionUpdate:
        req = ReqVersionUpdate(
            UpdateCommInfo(
                seq=self._current_seq.get_next(),
                product_id=self._channel_id,
                product_type={
                    "apk": ProductType.kProductTypeApk,
                    "res": ProductType.kProductTypeRes,
                }[type],
                req_type=UpdateRequestType.kUpdateReqStart,
                apk_version=current_apk_version.to_u64(),
                res_version=current_res_version.to_u64(),
                gameid=self._game_id,
                custom_cfg_on=False,
                moa_token="",
                auth_info=ClientAuthInfo(user_id=""),
            ),
            desc_info="",
            gray_info=ClientGrayInfo(user_id="", world_id=""),
        )

        return await self._request_version_update(req)
