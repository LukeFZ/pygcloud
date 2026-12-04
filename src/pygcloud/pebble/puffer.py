from bier.serialization import i64, i32, i8
from dataclasses import dataclass
from enum import Enum

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Annotated as custom
else:
    from bier.serialization import custom

from ._service import PebbleService
from ._serialization import PebbleSerializable, PebbleMetadata


class UpdateType(i32, Enum):
    kSeperateRes = 0
    kRes4DolphinApp = 1
    kRes4DolphinRes = 2


@dataclass(slots=True)
class UpdateCommInfo(PebbleSerializable):
    seq: custom[i32, PebbleMetadata(field_id=1)]
    gameid: custom[i64, PebbleMetadata(field_id=2)]
    product_id: custom[i32, PebbleMetadata(field_id=3)]
    resource_key: custom[str, PebbleMetadata(field_id=4)]
    business_data: custom[str, PebbleMetadata(field_id=5)]
    update_type: custom[UpdateType, PebbleMetadata(field_id=6)]
    dolphin_product_id: custom[i32, PebbleMetadata(field_id=7)]
    dolphin_app_version: custom[i64, PebbleMetadata(field_id=8)]
    dolphin_res_version: custom[i64, PebbleMetadata(field_id=9)]


@dataclass(slots=True)
class VersionAttr(PebbleSerializable):
    audit: custom[i8, PebbleMetadata(field_id=1)]
    gray: custom[i8, PebbleMetadata(field_id=2)]
    normal: custom[i8, PebbleMetadata(field_id=3)]


@dataclass(slots=True)
class ClientGrayInfo(PebbleSerializable):
    user_id: custom[str, PebbleMetadata(field_id=1)]
    world_id: custom[str, PebbleMetadata(field_id=2)]


@dataclass(slots=True)
class ClientAuthInfo(PebbleSerializable):
    user_id: custom[str, PebbleMetadata(field_id=1)]


@dataclass(slots=True)
class PufferUpdateReq(PebbleSerializable):
    comm: custom[UpdateCommInfo, PebbleMetadata(field_id=1)]
    desc: custom[str, PebbleMetadata(field_id=2)]
    version: custom[i64, PebbleMetadata(field_id=3)]
    version_attr: custom[VersionAttr, PebbleMetadata(field_id=4)]
    gray_info: custom[ClientGrayInfo, PebbleMetadata(field_id=5)]
    auth_info: custom[ClientAuthInfo, PebbleMetadata(field_id=6)]


@dataclass(slots=True)
class GetUpdateInfo_args(PebbleSerializable):
    req: custom[PufferUpdateReq, PebbleMetadata(field_id=1)]


@dataclass(slots=True)
class UpdateInfo(PebbleSerializable):
    url: custom[str, PebbleMetadata(field_id=1)]
    md5: custom[str, PebbleMetadata(field_id=2)]
    custom_str: custom[str, PebbleMetadata(field_id=3)]
    desc: custom[str, PebbleMetadata(field_id=4)]
    version: custom[i64, PebbleMetadata(field_id=5)]
    url2: custom[str, PebbleMetadata(field_id=6)]
    signature: custom[str, PebbleMetadata(field_id=7)]
    enable_p2p: custom[bool, PebbleMetadata(field_id=8)]
    rpath: custom[str, PebbleMetadata(field_id=9)]
    cdn_addr: custom[str, PebbleMetadata(field_id=10)]
    cdn_addr2: custom[str, PebbleMetadata(field_id=11)]
    hs_cdn_addr: custom[str, PebbleMetadata(field_id=12)]
    hs_cdn_addr2: custom[str, PebbleMetadata(field_id=13)]
    cdn_sign: custom[str, PebbleMetadata(field_id=14)]


@dataclass(slots=True)
class DownloadConfig(PebbleSerializable):
    ConfigID: custom[i32, PebbleMetadata(field_id=1)]
    PreferMode: custom[i32, PebbleMetadata(field_id=2)]
    FallbackMode: custom[i32, PebbleMetadata(field_id=3)]
    ExpectedHighSpeed: custom[i64, PebbleMetadata(field_id=4)]
    HighSpeedMinSize: custom[i64, PebbleMetadata(field_id=5)]


@dataclass(slots=True)
class PufferUpdateRsp(PebbleSerializable):
    result: custom[i32, PebbleMetadata(field_id=1)]
    comm: custom[UpdateCommInfo, PebbleMetadata(field_id=2)]
    update_info: custom[UpdateInfo, PebbleMetadata(field_id=3)]
    app_id: custom[str, PebbleMetadata(field_id=4)]
    download_config: custom[list[DownloadConfig], PebbleMetadata(field_id=5)]


@dataclass(slots=True)
class GetUpdateInfo_result(PebbleSerializable):
    success: custom[PufferUpdateRsp | None, PebbleMetadata(field_id=0)]


class PufferUpdateService(PebbleService):
    SERVICE_NAME = "PufferUpdateService"

    async def get_update_info(self, req: PufferUpdateReq) -> PufferUpdateRsp:
        return await self._invoke(
            "GetUpdateInfo", GetUpdateInfo_args(req), GetUpdateInfo_result
        )
