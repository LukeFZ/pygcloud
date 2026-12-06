from typing import TYPE_CHECKING
from dataclasses import dataclass
from enum import Enum

if TYPE_CHECKING:
    from typing import Annotated as custom
else:
    from bier.serialization import custom

from bier.serialization import u8, u16, u32, u64, i8, i32, i64

from ..tdr import TDRTLVBinarySerializable, tdr_str, tdr_bytes, TDRMetadata


class GCPCmd(u16, Enum):
    NONE = 0
    SYN = 0x1001
    ACK = 0x1002
    AUTH_REQ = 0x2001
    AUTH_RESP = 0x2002
    WAIT = 0x3002
    DATA = 0x4013
    TRANS_DATA = 0x4023
    CSTOP = 0x5001
    SSTOP = 0x5002
    BINGO = 0x6002
    AUTH_REFRESH_REQ = 0x7001
    AUTH_REFRESH_NOTIFY = 0x7002
    ROUTE_CHANGE = 0x8002
    HEART_BEAT = 0x9001


class GCPCompressMethod(u8, Enum):
    NONE = 0
    LZ4 = 1
    ZLIB = 2


class GCPRelayType(u8, Enum):
    JUMP_SERVER = 1
    NETWORK_FAILURE = 2


class GCPRouteType(u8, Enum):
    NONE = 0
    SPECIFY_ZONE = 1
    SPECIFY_SERVER = 2
    LOGIN_POSITION = 3
    SPECIFY_NAME = 4


class GCPKeyMethod(u8, Enum):
    NONE = 0
    AUTH = 1
    SERVER = 2
    RAW_DH = 3
    ENC_DH = 4


class GCPEncryptMethod(u8, Enum):
    NONE = 0
    TEA = 1
    TQCHAT = 2
    AES = 3
    AES2 = 4


class TSF4GSecEnc(u8, Enum):
    NONE = 0
    TEA = 1
    TQCHAT = 2
    AES = 3
    AES2 = 4
    RSA = 5


class GCPAuthType(u16, Enum):
    NONE = 0
    OAUTH = 0xFFFF


class GCPStopReason(u16, Enum):
    SVR_BUSY = 0x2711


class GCPAccountType(u16, Enum):
    NONE = 0
    TWChatOpenId = 0x1002
    TQChatOpenId = 0x1003
    Guest = 0x1006
    Apple = 0x2001


class GCPServerType(u8, Enum):
    TBUS = 0
    TCP = 1


class GCPPlatformId(u32, Enum):
    PC = 0
    UNKNOWN = 100
    ANDROID = 101
    IOS = 102
    MAC = 103
    WINDOWS = 104
    LINUX = 105
    SWITCH = 110
    PS = 120
    XBOX = 130
    HARMONY = 140


@dataclass(slots=True)
class GCPBase(TDRTLVBinarySerializable):
    magic: custom[u16, TDRMetadata(field_id=1)]
    head_version: custom[u16, TDRMetadata(field_id=2, is_version=True)]
    body_version: custom[u16, TDRMetadata(field_id=3)]
    command: custom[GCPCmd, TDRMetadata(field_id=4)]
    timestamp: custom[u32, TDRMetadata(field_id=5)]
    encrypted: custom[u8, TDRMetadata(field_id=6)]
    sequence: custom[u32, TDRMetadata(field_id=7)]
    head_len: custom[u32, TDRMetadata(field_id=8)]
    body_len: custom[u32, TDRMetadata(field_id=9)]


@dataclass(slots=True)
class TSF4GRawDHReq(TDRTLVBinarySerializable):
    a_size: custom[u16, TDRMetadata(field_id=1)]
    a: custom[tdr_bytes, TDRMetadata(field_id=2)]
    p: custom[tdr_bytes, TDRMetadata(field_id=3)]


@dataclass(slots=True)
class TSF4GEncDHInfo(TDRTLVBinarySerializable):
    enc_method: custom[u8, TDRMetadata(field_id=1)]
    enc_info_len: custom[u16, TDRMetadata(field_id=2)]
    enc_info: custom[tdr_bytes, TDRMetadata(field_id=3)]


@dataclass(slots=True)
class GCPKeyReq(TDRTLVBinarySerializable):
    none: custom[i8 | None, TDRMetadata(field_id=0)] = None
    raw: custom[TSF4GRawDHReq | None, TDRMetadata(field_id=3)] = None
    enc: custom[TSF4GEncDHInfo | None, TDRMetadata(field_id=4)] = None


@dataclass(slots=True)
class TSF4GIDValue(TDRTLVBinarySerializable):
    none: custom[i8 | None, TDRMetadata(field_id=0)] = None
    as_uint: custom[u32 | None, TDRMetadata(field_id=1)] = None
    as_ulong: custom[u64 | None, TDRMetadata(field_id=2)] = None
    as_string: custom[tdr_str | None, TDRMetadata(field_id=3)] = None


@dataclass(slots=True)
class TSF4GAccount(TDRTLVBinarySerializable):
    type: custom[GCPAccountType, TDRMetadata(field_id=1)]
    format: custom[u8, TDRMetadata(field_id=2)]
    value: custom[TSF4GIDValue, TDRMetadata(field_id=3, selector_name="format")]
    uid: custom[u64, TDRMetadata(field_id=4)]


@dataclass(slots=True)
class GCPRelay(TDRTLVBinarySerializable):
    position: custom[u32, TDRMetadata(field_id=1)]
    identity: custom[tdr_str, TDRMetadata(field_id=2)]
    server_id: custom[u64, TDRMetadata(field_id=3)]
    session_id: custom[i64, TDRMetadata(field_id=4)]
    server_type: custom[GCPServerType, TDRMetadata(field_id=5)]
    start_service_name: custom[tdr_str, TDRMetadata(field_id=6)]


@dataclass(slots=True)
class GCPRelayReqBody(TDRTLVBinarySerializable):
    relay_type: custom[u32, TDRMetadata(field_id=1)]
    relay_info: custom[GCPRelay, TDRMetadata(field_id=2)]


@dataclass(slots=True)
class O2AuthData(TDRTLVBinarySerializable):
    access_token: custom[tdr_str, TDRMetadata(field_id=1)]
    extend: custom[tdr_str, TDRMetadata(field_id=2)]


@dataclass(slots=True)
class GCPAuthReqBody(TDRTLVBinarySerializable):
    auth_type: custom[GCPAuthType, TDRMetadata(field_id=1)]
    game_token: custom[tdr_str, TDRMetadata(field_id=2)]
    x_gcloud_timestamp: custom[u32, TDRMetadata(field_id=4)]
    x_gcloud_token_version: custom[tdr_str, TDRMetadata(field_id=5)]
    oauth_data: custom[O2AuthData, TDRMetadata(field_id=6)]


@dataclass(slots=True)
class SpecifyZoneRouteInfo(TDRTLVBinarySerializable):
    type_id: custom[u32, TDRMetadata(field_id=1)]
    zone_id: custom[u32, TDRMetadata(field_id=2)]


@dataclass(slots=True)
class SpecifyServerRouteInfo(TDRTLVBinarySerializable):
    server_id: custom[u64, TDRMetadata(field_id=1)]
    server_type: custom[GCPServerType, TDRMetadata(field_id=2)]


@dataclass(slots=True)
class SpecifyNameRouteInfo(TDRTLVBinarySerializable):
    service_name: custom[tdr_str, TDRMetadata(field_id=1)]


@dataclass(slots=True)
class GCPRouteInfo(TDRTLVBinarySerializable):
    none: custom[i8 | None, TDRMetadata(field_id=0)] = None
    zone_route_info: custom[SpecifyZoneRouteInfo | None, TDRMetadata(field_id=1)] = None
    server_route_info: custom[
        SpecifyServerRouteInfo | None, TDRMetadata(field_id=2)
    ] = None
    login_position: custom[i8 | None, TDRMetadata(field_id=3)] = None
    name_route_info: custom[SpecifyNameRouteInfo | None, TDRMetadata(field_id=4)] = None


@dataclass(slots=True)
class GCPSynHead(TDRTLVBinarySerializable):
    key_method: custom[GCPKeyMethod, TDRMetadata(field_id=1)]
    key_info: custom[GCPKeyReq, TDRMetadata(field_id=2, selector_name="key_method")]
    enc_method: custom[GCPEncryptMethod, TDRMetadata(field_id=3)]
    game_id: custom[i64, TDRMetadata(field_id=4)]
    unit_id: custom[i32, TDRMetadata(field_id=5)]
    client_type: custom[GCPPlatformId, TDRMetadata(field_id=6)]
    account: custom[TSF4GAccount, TDRMetadata(field_id=7)]
    has_relay_info: custom[u8, TDRMetadata(field_id=8)]
    relay_req_info: custom[GCPRelayReqBody | None, TDRMetadata(field_id=9)]
    has_auth_info: custom[u8, TDRMetadata(field_id=10)]
    auth_req_info: custom[GCPAuthReqBody | None, TDRMetadata(field_id=11)]
    support_compress_method_list: custom[u8, TDRMetadata(field_id=12)]
    route_flag: custom[u8, TDRMetadata(field_id=13)]
    route_info: custom[
        GCPRouteInfo, TDRMetadata(field_id=14, selector_name="route_flag")
    ]
    reserved: custom[u32, TDRMetadata(field_id=15)]


@dataclass(slots=True)
class TSF4GKey(TDRTLVBinarySerializable):
    length: custom[u8, TDRMetadata(field_id=1)]
    value: custom[tdr_bytes, TDRMetadata(field_id=2)]


@dataclass(slots=True)
class TSF4GRawDHRsp(TDRTLVBinarySerializable):
    b_size: custom[u16, TDRMetadata(field_id=1)]
    b: custom[tdr_bytes, TDRMetadata(field_id=2)]


@dataclass(slots=True)
class GCPKeyRsp(TDRTLVBinarySerializable):
    none: custom[i8 | None, TDRMetadata(field_id=0)] = None
    key: custom[TSF4GKey | None, TDRMetadata(field_id=2)] = None
    raw: custom[TSF4GRawDHRsp | None, TDRMetadata(field_id=3)] = None
    enc: custom[TSF4GEncDHInfo | None, TDRMetadata(field_id=4)] = None


@dataclass(slots=True)
class GCPAckHead(TDRTLVBinarySerializable):
    enc_method: custom[GCPEncryptMethod, TDRMetadata(field_id=1)]
    key_method: custom[GCPKeyMethod, TDRMetadata(field_id=2)]
    key_info: custom[GCPKeyRsp, TDRMetadata(field_id=3, selector_name="key_method")]
    compress_method: custom[GCPCompressMethod, TDRMetadata(field_id=4)]
    compress_limit: custom[u32, TDRMetadata(field_id=5)]
    reserved: custom[u32, TDRMetadata(field_id=6)]


@dataclass(slots=True)
class GCPDataHead(TDRTLVBinarySerializable):
    compress_flag: custom[u8, TDRMetadata(field_id=1)]
    allow_lost: custom[u8, TDRMetadata(field_id=2)]
    route_flag: custom[u8, TDRMetadata(field_id=3)]
    route_info: custom[
        GCPRouteInfo, TDRMetadata(field_id=4, selector_name="route_flag")
    ]


@dataclass(slots=True)
class GCPExtHead(TDRTLVBinarySerializable):
    none: custom[i8 | None, TDRMetadata(field_id=0)] = None
    syn: custom[GCPSynHead | None, TDRMetadata(field_id=GCPCmd.SYN)] = None
    ack: custom[GCPAckHead | None, TDRMetadata(field_id=GCPCmd.ACK)] = None
    auth_req: custom[i8 | None, TDRMetadata(field_id=GCPCmd.AUTH_REQ)] = None
    auth_resp: custom[i8 | None, TDRMetadata(field_id=GCPCmd.AUTH_RESP)] = None
    wait: custom[i8 | None, TDRMetadata(field_id=GCPCmd.WAIT)] = None
    data: custom[GCPDataHead | None, TDRMetadata(field_id=GCPCmd.DATA)] = None
    cstop: custom[i8 | None, TDRMetadata(field_id=GCPCmd.CSTOP)] = None
    sstop: custom[i8 | None, TDRMetadata(field_id=GCPCmd.SSTOP)] = None
    bingo: custom[i8 | None, TDRMetadata(field_id=GCPCmd.BINGO)] = None
    auth_refresh_req: custom[
        i8 | None, TDRMetadata(field_id=GCPCmd.AUTH_REFRESH_REQ)
    ] = None
    auth_refresh_notify: custom[
        i8 | None, TDRMetadata(field_id=GCPCmd.AUTH_REFRESH_NOTIFY)
    ] = None
    route_change: custom[i8 | None, TDRMetadata(field_id=GCPCmd.ROUTE_CHANGE)] = None


@dataclass(slots=True)
class GCPHead(TDRTLVBinarySerializable):
    base: custom[GCPBase, TDRMetadata(field_id=1)]
    extend: custom[GCPExtHead, TDRMetadata(field_id=2, selector_name="base.command")]


@dataclass(slots=True)
class GCPAckBody(TDRTLVBinarySerializable):
    has_auth_info: custom[u8, TDRMetadata(field_id=1)]
    auth_res_info: custom[GCPAuthRspBody, TDRMetadata(field_id=2)]


@dataclass(slots=True)
class GCPAuthRefreshNotifyBody(TDRTLVBinarySerializable):
    auth_type: custom[GCPAuthType, TDRMetadata(field_id=1)]
    atk_len: custom[u16, TDRMetadata(field_id=2)]
    atk: custom[tdr_str, TDRMetadata(field_id=3)]
    atk_expire_in: custom[u32, TDRMetadata(field_id=4)]


@dataclass(slots=True)
class GCPAuthRefreshReq(TDRTLVBinarySerializable):
    reserve: custom[u32, TDRMetadata(field_id=1)]


@dataclass(slots=True)
class GCPBingoBody(TDRTLVBinarySerializable):
    relay_info: custom[GCPRelay, TDRMetadata(field_id=1)]
    compress_method: custom[GCPCompressMethod, TDRMetadata(field_id=2)]
    compress_limit: custom[u32, TDRMetadata(field_id=3)]


@dataclass(slots=True)
class GCPSStopBody(TDRTLVBinarySerializable):
    code: custom[u32, TDRMetadata(field_id=1)]
    ex_err_code: custom[u32, TDRMetadata(field_id=2)]


@dataclass(slots=True)
class GCPCStopBody(TDRTLVBinarySerializable):
    reserved: custom[u32, TDRMetadata(field_id=1)]


@dataclass(slots=True)
class GCPWaitBody(TDRTLVBinarySerializable):
    position: custom[u32, TDRMetadata(field_id=1)]
    total: custom[u32, TDRMetadata(field_id=2)]
    rough_time: custom[u32, TDRMetadata(field_id=3)]


@dataclass(slots=True)
class GCPAuthRspBody(TDRTLVBinarySerializable):
    account: custom[TSF4GAccount, TDRMetadata(field_id=1)]
    auth_type: custom[GCPAuthType, TDRMetadata(field_id=2)]
    atk: custom[tdr_str, TDRMetadata(field_id=3)]
    extend: custom[tdr_str, TDRMetadata(field_id=4)]


@dataclass(slots=True)
class GCPRouteChangeBody(TDRTLVBinarySerializable):
    server_id: custom[u64, TDRMetadata(field_id=1)]


@dataclass(slots=True)
class GCPBody(TDRTLVBinarySerializable):
    none: custom[i8 | None, TDRMetadata(field_id=GCPCmd.NONE)] = None
    syn: custom[i8 | None, TDRMetadata(field_id=GCPCmd.SYN)] = None
    ack: custom[GCPAckBody | None, TDRMetadata(field_id=GCPCmd.ACK)] = None
    auth_req: custom[GCPAuthReqBody | None, TDRMetadata(field_id=GCPCmd.AUTH_REQ)] = (
        None
    )
    auth_resp: custom[GCPAuthRspBody | None, TDRMetadata(field_id=GCPCmd.AUTH_RESP)] = (
        None
    )
    wait: custom[GCPWaitBody | None, TDRMetadata(field_id=GCPCmd.WAIT)] = None
    data: custom[i8 | None, TDRMetadata(field_id=GCPCmd.DATA)] = None
    cstop: custom[GCPCStopBody | None, TDRMetadata(field_id=GCPCmd.CSTOP)] = None
    sstop: custom[GCPSStopBody | None, TDRMetadata(field_id=GCPCmd.SSTOP)] = None
    bingo: custom[GCPBingoBody | None, TDRMetadata(field_id=GCPCmd.BINGO)] = None
    auth_refresh_req: custom[
        GCPAuthRefreshReq | None, TDRMetadata(field_id=GCPCmd.AUTH_REFRESH_REQ)
    ] = None
    auth_refresh_notify: custom[
        GCPAuthRefreshNotifyBody | None,
        TDRMetadata(field_id=GCPCmd.AUTH_REFRESH_NOTIFY),
    ] = None
    route_change: custom[
        GCPRouteChangeBody | None, TDRMetadata(field_id=GCPCmd.ROUTE_CHANGE)
    ] = None


if __name__ == "__main__":
    aaaa = GCPHead(
        base=GCPBase(0, 0, 0, GCPCmd.SYN, 0, 0, 0, 0, 1),
        extend=GCPExtHead(
            syn=GCPSynHead(
                GCPKeyMethod.NONE,
                GCPKeyReq(none=0),
                GCPEncryptMethod.NONE,
                0,
                0,
                GCPPlatformId.PC,
                TSF4GAccount(GCPAccountType.NONE, 0, TSF4GIDValue(none=0), 0),
                0,
                GCPRelayReqBody(0, GCPRelay(0, "", 0, 0, GCPServerType.TBUS, "")),
                1,
                GCPAuthReqBody(
                    GCPAuthType.NONE, "ads", 211, "asdas", O2AuthData("adsa", "bbb")
                ),
                0,
                0,
                GCPRouteInfo(none=0),
                0,
            ),
        ),
    )
    aaaa_b = aaaa.to_bytes()
    aaaa_bl = aaaa.to_bytes(use_varint=False)
    print(aaaa)
    print(aaaa_b.hex())

    aaaa_p = GCPHead.from_bytes(aaaa_b)
    aaaa_pb = GCPHead.from_bytes(aaaa_bl)
    print(aaaa_p)
    print(aaaa_pb)
    print(aaaa_p == aaaa_pb)
