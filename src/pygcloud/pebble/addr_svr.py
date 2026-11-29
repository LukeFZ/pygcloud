from pygcloud.pebble._serialization import (
    PebbleSerializable,
)
from bier.serialization import i64, i32
from dataclasses import dataclass

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Annotated as custom
else:
    from bier.serialization import custom

from ._service import PebbleService

# ruff: disable[F821]


@dataclass(slots=True)
class ReqQueryAddrInfo(PebbleSerializable):
    game_id: custom[i64, {"field_id": 1}]
    unit_id: custom[i64, {"field_id": 2}]
    service_name: custom[str, {"field_id": 3}]


@dataclass(slots=True)
class QueryAddrInfo_args(PebbleSerializable):
    req: custom[ReqQueryAddrInfo, {"field_id": 1}]


@dataclass(slots=True)
class AddressInfo(PebbleSerializable):
    ip: custom[str, {"field_id": 1}]
    port: custom[i32, {"field_id": 2}]


@dataclass(slots=True)
class RspQueryAddrInfo(PebbleSerializable):
    result: custom[i32, {"field_id": 1}]
    reason: custom[str, {"field_id": 2}]
    addr_info: custom[list[AddressInfo], {"field_id": 3}]


@dataclass(slots=True)
class QueryAddrInfo_result(PebbleSerializable):
    success: custom[RspQueryAddrInfo | None, {"field_id": 0}]


# ruff: enable[F821]


class AddressService(PebbleService):
    SERVICE_NAME = "QueryAddrSvr"

    async def query_addr_info(self, req: ReqQueryAddrInfo) -> RspQueryAddrInfo:
        return await self._invoke(
            "QueryAddrInfo", QueryAddrInfo_args(req), QueryAddrInfo_result
        )
