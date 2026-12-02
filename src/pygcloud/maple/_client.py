from bier.EndianedBinaryIO import EndianedBytesIO
from types import TracebackType
from typing import Self
from contextlib import AbstractAsyncContextManager

from ..uap import UAPConnection, UAPSpecifyIdRouteInfo
from ..util import Counter, Version
from .._proto.trpc.dmp.DirService import (
    DirServiceResult,
    DirServiceReq,
    DirTreeReq,
    RequestCmd,
    DirLeafReq,
    AccBatchReq,
    SingleDirTree,
)
from ._tree import TreeNodeEntry


class MapleClient(AbstractAsyncContextManager):
    _DEFAULT_PORT = 8085
    _DEFAULT_ROUTE_INFO = UAPSpecifyIdRouteInfo(1, 1)
    _DEFAULT_VERSION = Version()

    _uap: UAPConnection
    _game_id: int
    _route_info: UAPSpecifyIdRouteInfo

    _current_seq: Counter

    def __init__(
        self,
        url: str,
        game_id: int,
        port: int = _DEFAULT_PORT,
        route_info: UAPSpecifyIdRouteInfo = _DEFAULT_ROUTE_INFO,
    ):
        self._uap = UAPConnection(url, port, game_id)
        self._game_id = game_id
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
    def from_gcloud_url(cls, url: str) -> Self:
        # url: download.121602983-1-1.gcloudsvcs.com
        _, game_id_info, _ = url.split(".", 2)
        game_id, service_id, unit_id = [int(x) for x in game_id_info.split("-")]
        return cls(
            url,
            game_id,
            route_info=UAPSpecifyIdRouteInfo(service_id, unit_id),
        )

    async def _invoke(
        self, msg: DirServiceReq, command_id: RequestCmd
    ) -> DirServiceResult:
        result = await self._uap.invoke_command(
            self._route_info, command_id, bytes(msg)
        )
        return DirServiceResult.parse(result)

    async def get_all_server_dir_trees(self, open_id: str) -> DirServiceResult:
        return await self._invoke(
            DirServiceReq(self._game_id, open_id, 0),
            RequestCmd.kMethodGetSvrDirTreeAll,
        )

    async def get_server_dir_tree(
        self, open_id: str, platform_id: int
    ) -> DirServiceResult:
        return await self._invoke(
            DirServiceReq(self._game_id, open_id, 0, req_tree=DirTreeReq(platform_id)),
            RequestCmd.kMethodGetSvrDirTreeByID,
        )

    async def get_server_by_ids(
        self, open_id: str, platform_id: int, leaf_id: int
    ) -> DirServiceResult:
        return await self._invoke(
            DirServiceReq(
                self._game_id, open_id, 0, req_leaf=DirLeafReq(platform_id, leaf_id)
            ),
            RequestCmd.kMethodGetSvrDirTreeByID,
        )

    async def get_account_batch(
        self, open_id: str, platform_id: int, account_open_ids: list[str]
    ) -> DirServiceResult:
        return await self._invoke(
            DirServiceReq(
                self._game_id,
                open_id,
                0,
                req_acc_batch=AccBatchReq(platform_id, account_open_ids),
            ),
            RequestCmd.kMethodGetAccountBatch,
        )

    @staticmethod
    def parse_tree(tree: SingleDirTree) -> list[TreeNodeEntry]:
        assert tree.node_count is not None and tree.tree_bin is not None
        with EndianedBytesIO(tree.tree_bin, ">") as reader:
            return [TreeNodeEntry.read_from(reader) for _ in range(tree.node_count)]
