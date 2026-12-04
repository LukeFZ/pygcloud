from bier.serialization import i64, i32, i16, i8
from dataclasses import dataclass
from enum import Enum

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Annotated as custom
else:
    from bier.serialization import custom

from ._service import PebbleService
from ._serialization import PebbleSerializable, PebbleMetadata


class UpdateResultType(i32, Enum):
    kUpdateTypeNot = 0
    kUpdateTypeOptional = 1
    kUpdateTypeForce = 2


@dataclass(slots=True)
class CustomCfg(PebbleSerializable):
    level: custom[i16, PebbleMetadata(field_id=1)]
    cfg: custom[bytes, PebbleMetadata(field_id=2)]
    original_len: custom[i32, PebbleMetadata(field_id=3)]


class ProductType(i32, Enum):
    kProductTypeApk = 1
    kProductTypeRes = 2


class UpdateRequestType(i32, Enum):
    kUpdateReqStart = 1
    kUpdateReqGray = 2


@dataclass(slots=True)
class UpdateCommInfo(PebbleSerializable):
    seq: custom[i32, PebbleMetadata(field_id=1)]
    product_id: custom[i32, PebbleMetadata(field_id=2)]
    product_type: custom[ProductType, PebbleMetadata(field_id=3)]
    req_type: custom[UpdateRequestType, PebbleMetadata(field_id=4)]
    apk_version: custom[i64, PebbleMetadata(field_id=5)]
    res_version: custom[i64, PebbleMetadata(field_id=6)]
    business_data: custom[str, PebbleMetadata(field_id=7)]
    gameid: custom[i64, PebbleMetadata(field_id=8)]
    custom_cfg_on: custom[i16, PebbleMetadata(field_id=9)]
    moa_token: custom[str, PebbleMetadata(field_id=12)]
    auth_info: custom[ClientAuthInfo, PebbleMetadata(field_id=13)]


@dataclass(slots=True)
class ClientGrayInfo(PebbleSerializable):
    user_id: custom[str, PebbleMetadata(field_id=1)]
    client_ip: custom[str, PebbleMetadata(field_id=2)]
    world_id: custom[str, PebbleMetadata(field_id=3)]


@dataclass(slots=True)
class MoaLoginInfo(PebbleSerializable):
    token: custom[str, PebbleMetadata(field_id=1)]


@dataclass(slots=True)
class MsdkLoginInfo(PebbleSerializable):
    token: custom[str, PebbleMetadata(field_id=1)]
    channel_id: custom[int, PebbleMetadata(field_id=2)]


@dataclass(slots=True)
class AppIdentInfo(PebbleSerializable):
    token: custom[str, PebbleMetadata(field_id=1)]


@dataclass(slots=True)
class ClientAuthInfo(PebbleSerializable):
    user_id: custom[str, PebbleMetadata(field_id=1)]
    msdk_login: custom[MsdkLoginInfo, PebbleMetadata(field_id=2)]
    moa_login: custom[MoaLoginInfo, PebbleMetadata(field_id=3)]
    app_ident: custom[AppIdentInfo, PebbleMetadata(field_id=4)]


@dataclass(slots=True)
class ReqVersionUpdate(PebbleSerializable):
    comm_info: custom[UpdateCommInfo, PebbleMetadata(field_id=1)]
    desc_info: custom[str, PebbleMetadata(field_id=2)]
    gray_info: custom[ClientGrayInfo, PebbleMetadata(field_id=3)]


@dataclass(slots=True)
class ReqUpdateVersion_args(PebbleSerializable):
    req: custom[ReqVersionUpdate, PebbleMetadata(field_id=1)]


@dataclass(slots=True)
class VersionPackageInfo(PebbleSerializable):
    version: custom[i64, PebbleMetadata(field_id=1)]
    name: custom[str, PebbleMetadata(field_id=2)]
    description: custom[str, PebbleMetadata(field_id=3)]
    http_url: custom[str, PebbleMetadata(field_id=4)]
    md5sum: custom[str, PebbleMetadata(field_id=5)]
    custom_str: custom[str, PebbleMetadata(field_id=6)]
    attr: custom[VersionAttr, PebbleMetadata(field_id=7)]
    enable_p2p: custom[bool, PebbleMetadata(field_id=8)]
    custom_str2: custom[str, PebbleMetadata(field_id=9)]
    url: custom[str, PebbleMetadata(field_id=9)]
    cdn_addr: custom[str, PebbleMetadata(field_id=10)]
    cdn_addr2: custom[str, PebbleMetadata(field_id=11)]
    hs_cdn_addr: custom[str, PebbleMetadata(field_id=12)]
    hs_cdn_addr2: custom[str, PebbleMetadata(field_id=13)]
    cdn_sign: custom[str, PebbleMetadata(field_id=14)]


@dataclass(slots=True)
class VersionUpdateInfo(PebbleSerializable):
    package_info: custom[VersionPackageInfo, PebbleMetadata(field_id=1)]
    update_type: custom[UpdateResultType, PebbleMetadata(field_id=2)]
    verify_signature: custom[i32, PebbleMetadata(field_id=3)]
    download_config: custom[list[DownloadConfig], PebbleMetadata(field_id=4)]


@dataclass(slots=True)
class DownloadConfig(PebbleSerializable):
    ConfigID: custom[i32, PebbleMetadata(field_id=1)]
    PreferMode: custom[i32, PebbleMetadata(field_id=2)]
    FallbackMode: custom[i32, PebbleMetadata(field_id=3)]
    ExpectedHighSpeed: custom[i64, PebbleMetadata(field_id=4)]
    HighSpeedMinSize: custom[i64, PebbleMetadata(field_id=5)]


@dataclass(slots=True)
class VersionAttr(PebbleSerializable):
    audit: custom[i8, PebbleMetadata(field_id=1)]
    gray: custom[i8, PebbleMetadata(field_id=2)]
    normal: custom[i8, PebbleMetadata(field_id=3)]


@dataclass(slots=True)
class ResVersionUpdate(PebbleSerializable):
    result: custom[i32, PebbleMetadata(field_id=1)]
    comm_info: custom[UpdateCommInfo, PebbleMetadata(field_id=2)]
    update_info: custom[VersionUpdateInfo, PebbleMetadata(field_id=3)]
    app_id: custom[str, PebbleMetadata(field_id=4)]
    region_id: custom[i32, PebbleMetadata(field_id=5)]
    custom_cfg: custom[CustomCfg, PebbleMetadata(field_id=6)]
    src_atte: custom[VersionAttr, PebbleMetadata(field_id=7)]


@dataclass(slots=True)
class ReqUpdateVersion_result(PebbleSerializable):
    success: custom[ResVersionUpdate | None, PebbleMetadata(field_id=0)]


class VersionUpdateService(PebbleService):
    SERVICE_NAME = "VersionUpdate"

    async def req_update_version(self, req: ReqVersionUpdate) -> ResVersionUpdate:
        return await self._invoke(
            "ReqUpdateVersion", ReqUpdateVersion_args(req), ReqUpdateVersion_result
        )
