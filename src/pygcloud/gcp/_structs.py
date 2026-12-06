from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from typing import Annotated as custom
else:
    from bier.serialization import custom

from bier.serialization import (
    u8,
    u16,
    u32,
    u64,
    prefixed_length,
    static_length,
)

from ..tdr import (
    TDRBinarySerializable,
    TDROneofBinarySerializable,
    tdr_str,
    TDRMetadata,
)

from ._tlv_structs import (
    GCPCmd,
    GCPEncryptMethod,
    GCPRelayType,
    GCPAuthType,
    GCPCompressMethod,
    GCPKeyMethod,
    GCPPlatformId,
)

type gcp_bytes = custom[bytes, prefixed_length[u16]]
type gcp_str = custom[str, prefixed_length[u16]]


@dataclass(slots=True)
class TGCPBase(TDRBinarySerializable):
    magic: u16
    head_version: custom[u16, TDRMetadata(is_version=True)]
    body_version: u16
    command: GCPCmd
    encrypted: u8
    sequence: u32
    head_len: u32
    body_len: u32


@dataclass(slots=True)
class TSF4GRawDHReq(TDRBinarySerializable):
    a: gcp_bytes
    p: custom[bytes, static_length[0x40]]


@dataclass(slots=True)
class TSF4GEncDHInfo(TDRBinarySerializable):
    enc_method: GCPEncryptMethod
    enc_info: gcp_bytes


@dataclass(slots=True)
class TGCPKeyReq(TDROneofBinarySerializable):
    raw: custom[TSF4GRawDHReq | None, TDRMetadata(field_id=3)] = None
    enc: custom[TSF4GEncDHInfo | None, TDRMetadata(field_id=4)] = None


@dataclass(slots=True)
class TSF4GIDValue(TDROneofBinarySerializable):
    as_uint: custom[u32 | None, TDRMetadata(field_id=1)] = None
    as_ulong: custom[u64 | None, TDRMetadata(field_id=2)] = None
    as_string: custom[tdr_str | None, TDRMetadata(field_id=3)] = None


@dataclass(slots=True)
class TSF4GAccount(TDRBinarySerializable):
    type: u16
    format: u8
    value: custom[TSF4GIDValue, TDRMetadata(selector_name="format")]
    uid: u64


@dataclass(slots=True)
class TGCPRelay(TDRBinarySerializable):
    position: u32
    identity: custom[str, static_length[0x10]]
    server_id: u64


@dataclass(slots=True)
class TGCPRelayReqBody(TDRBinarySerializable):
    relay_type: GCPRelayType
    relay_info: TGCPRelay


@dataclass(slots=True)
class TSF4GAuthAppId(TDRBinarySerializable):
    app_id: gcp_bytes


@dataclass(slots=True)
class TSF4GAuthData(TDRBinarySerializable):
    auth_info: gcp_bytes


@dataclass(slots=True)
class TGCPAuthReqContent(TDRBinarySerializable):
    auth_type: GCPAuthType
    auth_app_id: TSF4GAuthAppId
    auth_data: TSF4GAuthData


@dataclass(slots=True)
class TGCPAuthReqBody(TDRBinarySerializable):
    auth_content: TGCPAuthReqContent
    trans_data: gcp_bytes


@dataclass(slots=True)
class SpecifyZoneRouteInfo(TDRBinarySerializable):
    type_id: u32
    zone_id: u32


@dataclass(slots=True)
class SpecifyServerRouteInfo(TDRBinarySerializable):
    server_id: u64


@dataclass(slots=True)
class SpecifyNameRouteInfo(TDRBinarySerializable):
    service_name: tdr_str


@dataclass(slots=True)
class SpecifyNameDataRouteInfo(TDRBinarySerializable):
    service_name: tdr_str
    user_data: tdr_str


@dataclass(slots=True)
class TGCPRouteInfo(TDROneofBinarySerializable):
    zone_route_info: custom[SpecifyZoneRouteInfo | None, TDRMetadata(field_id=1)] = None
    server_route_info: custom[
        SpecifyServerRouteInfo | None, TDRMetadata(field_id=2)
    ] = None
    name_route_info: custom[SpecifyNameRouteInfo | None, TDRMetadata(field_id=5)] = None
    name_data_route_info: custom[
        SpecifyNameDataRouteInfo | None, TDRMetadata(field_id=6)
    ] = None


@dataclass(slots=True)
class TSF4GSmallAccount(TDRBinarySerializable):
    type: u16
    format: u8
    value: custom[TSF4GIDValue, TDRMetadata(selector_name="format")]


@dataclass(slots=True)
class TGCPSynHead(TDRBinarySerializable):
    key_method: GCPKeyMethod
    key_info: custom[TGCPKeyReq, TDRMetadata(selector_name="key_method")]
    enc_method: GCPEncryptMethod
    service_id: u32
    client_type: GCPPlatformId
    account: TSF4GSmallAccount
    trans_mask: u32
    reserved_2: u32
    has_relay_info: u8
    relay_req_info: custom[
        TGCPRelayReqBody | None, TDRMetadata(optional_flag="has_relay_info")
    ]
    has_auth_info: u8
    auth_req_info: custom[
        TGCPAuthReqBody | None, TDRMetadata(optional_flag="has_auth_info")
    ]
    support_compress_method_list: u8
    route_flag: u8
    route_info: custom[TGCPRouteInfo, TDRMetadata(selector_name="route_flag")]
    reserved: u32
    ctrace_id: gcp_str


@dataclass(slots=True)
class TSF4GKey(TDRBinarySerializable):
    value: custom[bytes, prefixed_length[u8]]


@dataclass(slots=True)
class TSF4GRawDHRsp(TDRBinarySerializable):
    b: gcp_bytes


@dataclass(slots=True)
class TGCPKeyRsp(TDROneofBinarySerializable):
    key: custom[TSF4GKey | None, TDRMetadata(field_id=2)] = None
    raw: custom[TSF4GRawDHRsp | None, TDRMetadata(field_id=3)] = None
    enc: custom[TSF4GEncDHInfo | None, TDRMetadata(field_id=4)] = None


@dataclass(slots=True)
class TGCPAckHead(TDRBinarySerializable):
    key_method: GCPKeyMethod
    key_info: custom[TGCPKeyRsp, TDRMetadata(selector_name="key_method")]
    compress_method: GCPCompressMethod
    compress_limit: u32
    reserved: u32


@dataclass(slots=True)
class TGCPDataHead(TDRBinarySerializable):
    compress_flag: u8
    allow_lost: u8
    route_flag: u8
    route_info: custom[TGCPRouteInfo, TDRMetadata(selector_name="route_flag")]
    msg_splitter: custom[list[u16], prefixed_length[u8]]


@dataclass(slots=True)
class TGCPTransDataHead(TDRBinarySerializable):
    trans_type: u32
    seq: u32
    extend_data: gcp_bytes
    reserve_1: u32
    reserve_2: u32


@dataclass(slots=True)
class TGCPHeartBeatHead(TDRBinarySerializable):
    seq: u32
    timestamp: u32
    reserve_1: u32
    reserve_2: u32
    reserve_3: u32


@dataclass(slots=True)
class TGCPExtHead(TDROneofBinarySerializable):
    syn: custom[TGCPSynHead | None, TDRMetadata(field_id=GCPCmd.SYN)] = None
    ack: custom[TGCPAckHead | None, TDRMetadata(field_id=GCPCmd.ACK)] = None
    data: custom[TGCPDataHead | None, TDRMetadata(field_id=GCPCmd.DATA)] = None
    trans_data: custom[
        TGCPTransDataHead | None, TDRMetadata(field_id=GCPCmd.TRANS_DATA)
    ] = None
    heart_beat: custom[
        TGCPHeartBeatHead | None, TDRMetadata(field_id=GCPCmd.HEART_BEAT)
    ] = None


@dataclass(slots=True)
class TGCPHead(TDRBinarySerializable):
    base: TGCPBase
    extend: custom[TGCPExtHead, TDRMetadata(selector_name="base.command")]


@dataclass(slots=True)
class TGCPAuthRspBody(TDRBinarySerializable):
    account: TSF4GAccount
    auth_type: GCPAuthType
    atk: gcp_str
    atk_expire_in: u32
    rtk: gcp_str
    rtk_expire_in: u32
    auth_ex_data_version: u16
    auth_ex_data: gcp_str


@dataclass(slots=True)
class TGCPAckBody(TDRBinarySerializable):
    has_auth_info: u8
    auth_result_info: custom[
        TGCPAuthRspBody | None, TDRMetadata(optional_flag="has_auth_info")
    ]
    trace_id: gcp_str


@dataclass(slots=True)
class TGCPAuthRefreshNotifyBody(TDRBinarySerializable):
    auth_type: GCPAuthType
    atk: gcp_str
    atk_expire_in: u32


@dataclass(slots=True)
class TGCPAuthRefreshReq(TDRBinarySerializable):
    reserve: u32


@dataclass(slots=True)
class TGCPBingoBody(TDRBinarySerializable):
    relay_info: TGCPRelay
    compress_method: GCPCompressMethod
    compress_limit: u32
    trans_mask: u32
    reserve_1: u32
    reserve_2: u32
    reserve_3: u32


@dataclass(slots=True)
class TGCPCStopBody(TDRBinarySerializable):
    reserved: u32


@dataclass(slots=True)
class TGCPRouteChangeBody(TDRBinarySerializable):
    server_id: u64


@dataclass(slots=True)
class TGCPSStopBody(TDRBinarySerializable):
    code: u32
    ex_err_code: u32
    tconnd_ip: u32
    tconnd_port: u16
    tconnd_id: custom[str, static_length[0x20]]


@dataclass(slots=True)
class TGCPWaitBody(TDRBinarySerializable):
    position: u32
    total: u32
    rough_time: u32


@dataclass(slots=True)
class TGCPBody(TDROneofBinarySerializable):
    ack: custom[TGCPAckBody | None, TDRMetadata(field_id=GCPCmd.ACK)] = None
    auth_req: custom[TGCPAuthReqBody | None, TDRMetadata(field_id=GCPCmd.AUTH_REQ)] = (
        None
    )
    auth_resp: custom[
        TGCPAuthRspBody | None, TDRMetadata(field_id=GCPCmd.AUTH_RESP)
    ] = None
    wait: custom[TGCPWaitBody | None, TDRMetadata(field_id=GCPCmd.WAIT)] = None
    cstop: custom[TGCPCStopBody | None, TDRMetadata(field_id=GCPCmd.CSTOP)] = None
    sstop: custom[TGCPSStopBody | None, TDRMetadata(field_id=GCPCmd.SSTOP)] = None
    bingo: custom[TGCPBingoBody | None, TDRMetadata(field_id=GCPCmd.BINGO)] = None
    auth_refresh_req: custom[
        TGCPAuthRefreshReq | None, TDRMetadata(field_id=GCPCmd.AUTH_REFRESH_REQ)
    ] = None
    auth_refresh_notify: custom[
        TGCPAuthRefreshNotifyBody | None,
        TDRMetadata(field_id=GCPCmd.AUTH_REFRESH_NOTIFY),
    ] = None
    route_change: custom[
        TGCPRouteChangeBody | None, TDRMetadata(field_id=GCPCmd.ROUTE_CHANGE)
    ] = None


@dataclass(slots=True)
class TSF4GO2Token(TDRBinarySerializable):
    data: custom[bytes, prefixed_length[u8]]
    expire: u32
    rsv32: u32
    rsv64: u64


type TSF4GO2TokenBig = (
    TSF4GO2Token  # we don't do length checks for big the buffer is (3072 bytes vs. 256)
)


@dataclass(slots=True)
class TSF4GO2UnifiedAuth(TDRBinarySerializable):
    has_atk: u8
    atk: custom[TSF4GO2TokenBig | None, TDRMetadata(optional_flag="has_atk")]
    has_rtk: u8
    rtk: custom[TSF4GO2Token | None, TDRMetadata(optional_flag="has_rtk")]
    has_code: u8
    code: custom[TSF4GO2Token | None, TDRMetadata(optional_flag="has_code")]
    has_rsv: u8
    rsv: custom[TSF4GO2Token | None, TDRMetadata(optional_flag="has_rsv")]


if __name__ == "__main__":
    pass
