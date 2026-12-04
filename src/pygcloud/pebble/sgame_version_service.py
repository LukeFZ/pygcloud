from bier.serialization import i64, i32, i16
from dataclasses import dataclass
from enum import Enum

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Annotated as custom
else:
    from bier.serialization import custom

from ._service import PebbleService
from ._serialization import PebbleSerializable, PebbleMetadata


@dataclass(slots=True)
class ReqSubPatch(PebbleSerializable):
    sub_id: custom[i32, PebbleMetadata(field_id=1)]
    version: custom[i64, PebbleMetadata(field_id=2)]
    pend_version: custom[i64, PebbleMetadata(field_id=3)]


@dataclass(slots=True)
class OneProductReq(PebbleSerializable):
    product_id: custom[i32, PebbleMetadata(field_id=1)]
    res_version: custom[i64, PebbleMetadata(field_id=2)]
    app_version: custom[i64, PebbleMetadata(field_id=3)]
    pend_version: custom[i64, PebbleMetadata(field_id=4)]
    sub_list: custom[list[ReqSubPatch], PebbleMetadata(field_id=5)]
    custom_cfg_on: custom[i16, PebbleMetadata(field_id=6)]


@dataclass(slots=True)
class UpdateMultiReq(PebbleSerializable):
    seq: custom[i32, PebbleMetadata(field_id=1)]
    gameid: custom[i64, PebbleMetadata(field_id=2)]
    multi_req: custom[list[OneProductReq], PebbleMetadata(field_id=3)]


@dataclass(slots=True)
class CheckUpdateMulti_args(PebbleSerializable):
    req: custom[UpdateMultiReq, PebbleMetadata(field_id=1)]


class UpdateResultType(i32, Enum):
    kUpdateTypeNot = 0
    kUpdateTypeOptional = 1
    kUpdateTypeForce = 2


@dataclass(slots=True)
class OnePkgInfo(PebbleSerializable):
    version: custom[i64, PebbleMetadata(field_id=1)]
    url: custom[str, PebbleMetadata(field_id=2)]
    md5: custom[str, PebbleMetadata(field_id=3)]
    size: custom[i64, PebbleMetadata(field_id=4)]
    desc: custom[str, PebbleMetadata(field_id=5)]
    custom_str: custom[str, PebbleMetadata(field_id=6)]
    name: custom[str, PebbleMetadata(field_id=7)]
    from_version: custom[i64, PebbleMetadata(field_id=8)]
    enable_p2p: custom[bool, PebbleMetadata(field_id=9)]
    enable_p2pv2: custom[bool, PebbleMetadata(field_id=10)]


@dataclass(slots=True)
class SubPatchPkgInfo(PebbleSerializable):
    version: custom[i64, PebbleMetadata(field_id=1)]
    url: custom[str, PebbleMetadata(field_id=2)]
    md5: custom[str, PebbleMetadata(field_id=3)]
    size: custom[i32, PebbleMetadata(field_id=4)]
    from_version: custom[i64, PebbleMetadata(field_id=5)]


@dataclass(slots=True)
class ResSubPatch(PebbleSerializable):
    sub_id: custom[i32, PebbleMetadata(field_id=1)]
    result: custom[i32, PebbleMetadata(field_id=2)]
    update_type: custom[UpdateResultType, PebbleMetadata(field_id=3)]
    pkg_info: custom[SubPatchPkgInfo, PebbleMetadata(field_id=4)]


@dataclass(slots=True)
class CustomCfg(PebbleSerializable):
    level: custom[i16, PebbleMetadata(field_id=1)]
    cfg: custom[bytes, PebbleMetadata(field_id=2)]
    original_len: custom[i32, PebbleMetadata(field_id=3)]


@dataclass(slots=True)
class OneProductRsp(PebbleSerializable):
    product_id: custom[i32, PebbleMetadata(field_id=1)]
    result: custom[i32, PebbleMetadata(field_id=2)]
    update_type: custom[UpdateResultType, PebbleMetadata(field_id=3)]
    pkg: custom[OnePkgInfo, PebbleMetadata(field_id=4)]
    sub_list: custom[list[ResSubPatch], PebbleMetadata(field_id=5)]
    url_prefix: custom[str, PebbleMetadata(field_id=6)]
    url_prefix2: custom[str, PebbleMetadata(field_id=7)]
    custom_cfg: custom[CustomCfg, PebbleMetadata(field_id=8)]


@dataclass(slots=True)
class UpdateMultiRsp(PebbleSerializable):
    seq: custom[i32, PebbleMetadata(field_id=1)]
    result: custom[i32, PebbleMetadata(field_id=2)]
    multi_rsp: custom[list[OneProductRsp], PebbleMetadata(field_id=3)]
    app_id: custom[str, PebbleMetadata(field_id=4)]


@dataclass(slots=True)
class CheckUpdateMulti_result(PebbleSerializable):
    success: custom[UpdateMultiRsp | None, PebbleMetadata(field_id=0)]


class ProductType(i32, Enum):
    kProductTypeApk = 1
    kProductTypeRes = 2
    kProductTypeFix = 3
    kProductTypeFixODRes = 4
    kProductTypeRes2 = 5
    kProductTypeLnchrRes = 6
    kProductTypeAppAttach = 7


class UpdateRequestType(i32, Enum):
    kUpdateReqStart = 1
    kUpdateReqGray = 2
    kUpdateReqPre = 3


class CPUArch(i32, Enum):
    kArch64 = 0
    kArch32 = 1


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
    pend_version: custom[i64, PebbleMetadata(field_id=10)]
    arch: custom[CPUArch, PebbleMetadata(field_id=11)]
    auth_token: custom[str, PebbleMetadata(field_id=12)]


@dataclass(slots=True)
class ClientGrayInfo(PebbleSerializable):
    user_id: custom[str, PebbleMetadata(field_id=1)]
    client_ip: custom[str, PebbleMetadata(field_id=2)]
    world_id: custom[str, PebbleMetadata(field_id=3)]


@dataclass(slots=True)
class PackagesVersion(PebbleSerializable):
    version: custom[i64, PebbleMetadata(field_id=1)]
    pkg_list_enc: custom[str, PebbleMetadata(field_id=2)]


@dataclass(slots=True)
class ReqPackages(PebbleSerializable):
    versions: custom[list[PackagesVersion], PebbleMetadata(field_id=1)]
    pend_versions: custom[list[PackagesVersion], PebbleMetadata(field_id=2)]


@dataclass(slots=True)
class MoaLoginInfo(PebbleSerializable):
    token: custom[str, PebbleMetadata(field_id=1)]


@dataclass(slots=True)
class MsdkLoginInfo(PebbleSerializable):
    channel_id: custom[int, PebbleMetadata(field_id=1)]
    token: custom[str, PebbleMetadata(field_id=2)]


@dataclass(slots=True)
class AppIdentInfo(PebbleSerializable):
    token: custom[str, PebbleMetadata(field_id=1)]


@dataclass(slots=True)
class AuthInfo(PebbleSerializable):
    user_id: custom[str, PebbleMetadata(field_id=1)]
    moa_login: custom[MoaLoginInfo, PebbleMetadata(field_id=2)]
    msdk_login: custom[MsdkLoginInfo, PebbleMetadata(field_id=3)]
    app_ident: custom[AppIdentInfo, PebbleMetadata(field_id=4)]


@dataclass(slots=True)
class ReqVersionUpdate(PebbleSerializable):
    comm_info: custom[UpdateCommInfo, PebbleMetadata(field_id=1)]
    desc_info: custom[str, PebbleMetadata(field_id=2)]
    gray_info: custom[ClientGrayInfo, PebbleMetadata(field_id=3)]
    sub_list: custom[list[ReqSubPatch], PebbleMetadata(field_id=4)]
    fix_list: custom[list[i64], PebbleMetadata(field_id=5)]
    pkg_list: custom[ReqPackages, PebbleMetadata(field_id=6)]
    auth_info: custom[AuthInfo, PebbleMetadata(field_id=7)]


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
    enable_p2p: custom[bool, PebbleMetadata(field_id=7)]
    size: custom[i32, PebbleMetadata(field_id=8)]
    from_version: custom[i64, PebbleMetadata(field_id=9)]
    enable_p2pv2: custom[bool, PebbleMetadata(field_id=10)]
    app_custom_str: custom[str, PebbleMetadata(field_id=11)]


@dataclass(slots=True)
class PreupdateResInfo(PebbleSerializable):
    to_version: custom[i64, PebbleMetadata(field_id=1)]
    app_version: custom[i64, PebbleMetadata(field_id=2)]
    app_custom_str: custom[str, PebbleMetadata(field_id=3)]
    res_custom_str: custom[str, PebbleMetadata(field_id=4)]


@dataclass(slots=True)
class SrcVersionInfo(PebbleSerializable):
    custom_str: custom[str, PebbleMetadata(field_id=1)]


@dataclass(slots=True)
class LatestLnchrResInfo(PebbleSerializable):
    version: custom[i64, PebbleMetadata(field_id=1)]
    url: custom[str, PebbleMetadata(field_id=2)]
    md5: custom[str, PebbleMetadata(field_id=3)]
    size: custom[i32, PebbleMetadata(field_id=4)]


@dataclass(slots=True)
class VersionUpdateInfo(PebbleSerializable):
    package_info: custom[VersionPackageInfo, PebbleMetadata(field_id=1)]
    update_type: custom[UpdateResultType, PebbleMetadata(field_id=2)]
    can_gray_update: custom[bool, PebbleMetadata(field_id=3)]
    url_prefix: custom[str, PebbleMetadata(field_id=4)]
    url_prefix2: custom[str, PebbleMetadata(field_id=5)]
    sub_list: custom[list[ResSubPatch], PebbleMetadata(field_id=6)]
    can_preupdate: custom[bool, PebbleMetadata(field_id=7)]
    pre_info: custom[PreupdateResInfo, PebbleMetadata(field_id=8)]
    src_info: custom[SrcVersionInfo, PebbleMetadata(field_id=9)]
    res_info: custom[LatestResInfo, PebbleMetadata(field_id=10)]
    lnchr_info: custom[LatestLnchrResInfo, PebbleMetadata(field_id=11)]


@dataclass(slots=True)
class DiffNode(PebbleSerializable):
    from_version: custom[i64, PebbleMetadata(field_id=1)]
    to_version: custom[i64, PebbleMetadata(field_id=2)]
    url: custom[str, PebbleMetadata(field_id=3)]
    cures_url: custom[str, PebbleMetadata(field_id=4)]
    cures_md5: custom[str, PebbleMetadata(field_id=5)]
    child_cnt: custom[i16, PebbleMetadata(field_id=6)]
    pkg_diff_bitmap: custom[bytes, PebbleMetadata(field_id=7)]
    head_pkgs: custom[str, PebbleMetadata(field_id=8)]
    size_list: custom[str, PebbleMetadata(field_id=9)]
    comp_cures_url: custom[str, PebbleMetadata(field_id=10)]
    comp_cures_md5: custom[str, PebbleMetadata(field_id=11)]
    cures_size: custom[i32, PebbleMetadata(field_id=12)]
    cures_crc: custom[str, PebbleMetadata(field_id=13)]


@dataclass(slots=True)
class SolutionTrees(PebbleSerializable):
    diff_list: custom[list[DiffNode], PebbleMetadata(field_id=1)]
    obsolete_pkgs: custom[bytes, PebbleMetadata(field_id=2)]


@dataclass(slots=True)
class LatestResInfo(PebbleSerializable):
    version: custom[i64, PebbleMetadata(field_id=1)]
    url: custom[str, PebbleMetadata(field_id=2)]
    md5: custom[str, PebbleMetadata(field_id=3)]
    size: custom[i32, PebbleMetadata(field_id=4)]
    description: custom[str, PebbleMetadata(field_id=5)]
    custom_str: custom[str, PebbleMetadata(field_id=6)]


@dataclass(slots=True)
class ResPkgInfoV2(PebbleSerializable):
    trees: custom[SolutionTrees, PebbleMetadata(field_id=1)]
    latest: custom[LatestResInfo, PebbleMetadata(field_id=2)]
    url_prefix: custom[str, PebbleMetadata(field_id=3)]
    url_prefix2: custom[str, PebbleMetadata(field_id=4)]
    update_type: custom[UpdateResultType, PebbleMetadata(field_id=5)]
    can_preupdate: custom[bool, PebbleMetadata(field_id=6)]
    pre_info: custom[PreupdateResInfo, PebbleMetadata(field_id=7)]
    enable_p2p: custom[bool, PebbleMetadata(field_id=8)]
    enable_p2pv2: custom[bool, PebbleMetadata(field_id=9)]
    redundant_download: custom[bool, PebbleMetadata(field_id=10)]
    compress_cures: custom[bool, PebbleMetadata(field_id=11)]


class CdnAuthMethod(i32, Enum):
    kCdnAuthNot = 0
    kCdnAuthSig = 1
    kCdnAuthKey = 2


@dataclass(slots=True)
class CdnAuthInfo(PebbleSerializable):
    method: custom[CdnAuthMethod, PebbleMetadata(field_id=1)]
    sig: custom[str, PebbleMetadata(field_id=2)]
    key: custom[str, PebbleMetadata(field_id=3)]


@dataclass(slots=True)
class ResVersionUpdate(PebbleSerializable):
    result: custom[i32, PebbleMetadata(field_id=1)]
    comm_info: custom[UpdateCommInfo, PebbleMetadata(field_id=2)]
    update_info: custom[VersionUpdateInfo, PebbleMetadata(field_id=3)]
    app_id: custom[str, PebbleMetadata(field_id=4)]
    region_id: custom[i32, PebbleMetadata(field_id=5)]
    custom_cfg: custom[CustomCfg, PebbleMetadata(field_id=6)]
    pkg_info_v2: custom[ResPkgInfoV2, PebbleMetadata(field_id=7)]
    cdn_auth: custom[CdnAuthInfo, PebbleMetadata(field_id=8)]


@dataclass(slots=True)
class ReqUpdateVersion_result(PebbleSerializable):
    success: custom[ResVersionUpdate | None, PebbleMetadata(field_id=0)]


class SGameVersionUpdateService(PebbleService):
    SERVICE_NAME = "VersionUpdate"

    async def check_update_multi(self, req: UpdateMultiReq) -> UpdateMultiRsp:
        return await self._invoke(
            "CheckUpdateMulti", CheckUpdateMulti_args(req), CheckUpdateMulti_result
        )

    async def req_update_version(self, req: ReqVersionUpdate) -> ResVersionUpdate:
        return await self._invoke(
            "ReqUpdateVersion", ReqUpdateVersion_args(req), ReqUpdateVersion_result
        )
