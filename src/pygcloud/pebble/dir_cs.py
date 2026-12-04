from bier.serialization import i64, i32
from dataclasses import dataclass

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Annotated as custom
else:
    from bier.serialization import custom

from ._service import PebbleService
from ._serialization import PebbleSerializable, PebbleMetadata


@dataclass(slots=True)
class FriendSvrReq(PebbleSerializable):
    game_id: custom[i64, PebbleMetadata(field_id=1)]
    openid: custom[str, PebbleMetadata(field_id=2)]
    platform_id: custom[i32, PebbleMetadata(field_id=3)]
    token: custom[str, PebbleMetadata(field_id=4)]
    msdk_params: custom[str, PebbleMetadata(field_id=5)]
    async_id: custom[i64, PebbleMetadata(field_id=6)]


@dataclass(slots=True)
class get_friend_server_args(PebbleSerializable):
    req: custom[FriendSvrReq, PebbleMetadata(field_id=1)]


@dataclass(slots=True)
class AccountDirInfo(PebbleSerializable):
    openid: custom[str, PebbleMetadata(field_id=1)]
    tree_id: custom[i32, PebbleMetadata(field_id=2)]
    leaf_id: custom[i32, PebbleMetadata(field_id=3)]
    login_time: custom[i64, PebbleMetadata(field_id=4)]
    role_id: custom[i64, PebbleMetadata(field_id=5)]
    role_level: custom[i32, PebbleMetadata(field_id=6)]
    role_name: custom[str, PebbleMetadata(field_id=7)]
    user_data: custom[str, PebbleMetadata(field_id=8)]


@dataclass(slots=True)
class FriendInfo(PebbleSerializable):
    acc: custom[AccountDirInfo, PebbleMetadata(field_id=1)]
    user_info: custom[str, PebbleMetadata(field_id=2)]


@dataclass(slots=True)
class FriendSvrResult(PebbleSerializable):
    result: custom[i32, PebbleMetadata(field_id=1)]
    friends: custom[list[FriendInfo], PebbleMetadata(field_id=2)]
    app_id: custom[str, PebbleMetadata(field_id=3)]
    expire_time: custom[i64, PebbleMetadata(field_id=4)]


@dataclass(slots=True)
class get_friend_server_result(PebbleSerializable):
    success: custom[FriendSvrResult | None, PebbleMetadata(field_id=0)]


@dataclass(slots=True)
class get_server_by_id_args(PebbleSerializable):
    gameid: custom[i64, PebbleMetadata(field_id=1)]
    openid: custom[str, PebbleMetadata(field_id=2)]
    platform_id: custom[i32, PebbleMetadata(field_id=3)]
    leaf_id: custom[i32, PebbleMetadata(field_id=4)]
    async_id: custom[i64, PebbleMetadata(field_id=5)]


@dataclass(slots=True)
class SingleDirTree(PebbleSerializable):
    node_count: custom[i32, PebbleMetadata(field_id=1)]
    tree_bin: custom[bytes, PebbleMetadata(field_id=2)]
    account_info: custom[list[AccountDirInfo], PebbleMetadata(field_id=3)]


@dataclass(slots=True)
class DirTreeResult(PebbleSerializable):
    result: custom[i32, PebbleMetadata(field_id=1)]
    trees: custom[list[SingleDirTree], PebbleMetadata(field_id=2)]
    app_id: custom[str, PebbleMetadata(field_id=3)]


@dataclass(slots=True)
class get_server_by_id_result(PebbleSerializable):
    success: custom[DirTreeResult | None, PebbleMetadata(field_id=0)]


@dataclass(slots=True)
class get_server_dirtree_all_args(PebbleSerializable):
    gameid: custom[i64, PebbleMetadata(field_id=1)]
    openid: custom[str, PebbleMetadata(field_id=2)]
    async_id: custom[i64, PebbleMetadata(field_id=3)]


@dataclass(slots=True)
class get_server_dirtree_all_result(PebbleSerializable):
    success: custom[DirTreeResult | None, PebbleMetadata(field_id=0)]


@dataclass(slots=True)
class get_server_dirtree_by_id_args(PebbleSerializable):
    gameid: custom[i64, PebbleMetadata(field_id=1)]
    openid: custom[str, PebbleMetadata(field_id=2)]
    platform_id: custom[i32, PebbleMetadata(field_id=3)]
    async_id: custom[i64, PebbleMetadata(field_id=4)]


@dataclass(slots=True)
class get_server_dirtree_by_id_result(PebbleSerializable):
    success: custom[DirTreeResult | None, PebbleMetadata(field_id=0)]


class DirService(PebbleService):
    SERVICE_NAME = "DirService"

    async def get_friend_server(self, req: FriendSvrReq) -> FriendSvrResult:
        return await self._invoke(
            "get_friend_server", get_friend_server_args(req), get_friend_server_result
        )

    async def get_server_by_ids(
        self, gameid: int, openid: str, platform_id: int, leaf_id: int, async_id: int
    ) -> DirTreeResult:
        return await self._invoke(
            "get_server_by_ids",
            get_server_by_id_args(gameid, openid, platform_id, leaf_id, async_id),
            get_server_by_id_result,
        )

    async def get_server_dirtree_all(
        self, gameid: int, openid: str, async_id: int
    ) -> DirTreeResult:
        return await self._invoke(
            "get_server_dirtree_all",
            get_server_dirtree_all_args(gameid, openid, async_id),
            get_server_dirtree_all_result,
        )

    async def get_server_dirtree_by_id(
        self, gameid: int, openid: str, platform_id: int, async_id: int
    ) -> DirTreeResult:
        return await self._invoke(
            "get_server_dirtree_by_id",
            get_server_dirtree_by_id_args(gameid, openid, platform_id, async_id),
            get_server_dirtree_by_id_result,
        )
