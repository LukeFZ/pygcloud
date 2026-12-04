from bier.serialization import (
    u8,
    u16,
    u32,
    u64,
    prefixed_length,
    TypeNode,
)
from bier.EndianedBinaryIO import EndianedReaderIOBase, EndianedWriterIOBase
from dataclasses import dataclass
from enum import Enum
from typing import Annotated, TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Annotated as custom
else:
    from bier.serialization import custom

from ..tdr import TDRBinarySerializable, TDROneofBinarySerializable, TDRMetadata


class UAPCommand(u16, Enum):
    SYN = 0x1001
    ACK = 0x1002
    SYN_DATA = 0x2001
    ACK_DATA = 0x2002
    DATA_UP = 0x4001
    DATA_DOWN = 0x4002
    CSTOP = 0x5001
    SSTOP = 0x5002
    HEARTBEAT = 0x9001


class PlatformID(u32, Enum):
    PC = 0
    UNKNOWN = 100
    ANDROID = 101
    IOS = 102
    MAC = 103
    WINDOWS = 104
    SWITCH = 110
    PLAYSTATION = 120
    XBOX = 130
    HARMONY = 140


class ChannelID(u16, Enum):
    NONE = 0
    TWCHAT = 1
    TQCHAT = 2
    GUEST = 3
    FACEBOOK = 4
    GAME_CENTER = 5
    GOOGLE_PLAY = 6
    TWITTER = 9
    GARENA = 10
    LINE = 14
    APPLE = 15
    KWAI = 17
    WEGAME = 101


class CompressionMethod(u8, Enum):
    NONE = 0
    LZ4 = 1
    ZLIB = 2


@dataclass(frozen=True)
class NullTerminatedStringNode(TypeNode[str]):
    def read_from(self, reader: EndianedReaderIOBase, context=None):
        length = reader.read_u32()
        data = reader.read(length)
        assert data[-1] == 0

        return data[:-1].decode()

    def write_to(self, value: str, writer: EndianedWriterIOBase, context=None):
        enc = value.encode()
        writer.write_u32(len(enc) + 1)
        writer.write(enc)
        writer.write_u8(0)
        return 4 + len(enc) + 1


type null_terminated_string = Annotated[str, NullTerminatedStringNode]


@dataclass(slots=True)
class UAPKeyReq(TDROneofBinarySerializable):
    key: custom[bytes | None, prefixed_length[u8], TDRMetadata(field_id=1)] = None


@dataclass(slots=True)
class UAPAccount(TDRBinarySerializable):
    type: ChannelID
    data: null_terminated_string


@dataclass(slots=True)
class UAPSynHead(TDRBinarySerializable):
    key_method: u8
    key: custom[UAPKeyReq, TDRMetadata(selector_name="key_method")]
    game_id: u64
    client_type: PlatformID
    account: UAPAccount
    reserved0: u32
    reserved1: u32
    client_data: custom[null_terminated_string | None, TDRMetadata(version=2)] = None


@dataclass(slots=True)
class UAPSpecifyIdRouteInfo(TDRBinarySerializable):
    service_id: u8
    unit_id: u8


@dataclass(slots=True)
class UAPSpecifyNameRouteInfo(TDRBinarySerializable):
    unit_name: null_terminated_string
    service_name: null_terminated_string


@dataclass(slots=True)
class UAPSpecifyNameDataRouteInfo(TDRBinarySerializable):
    unit_name: null_terminated_string
    service_name: null_terminated_string
    user_data: null_terminated_string


@dataclass(slots=True)
class UAPRouteInfo(TDROneofBinarySerializable):
    specify_id: custom[UAPSpecifyIdRouteInfo | None, TDRMetadata(field_id=1)] = None
    specify_name: custom[UAPSpecifyNameRouteInfo | None, TDRMetadata(field_id=2)] = None
    specify_name_data: custom[
        UAPSpecifyNameDataRouteInfo | None, TDRMetadata(field_id=3)
    ] = None


@dataclass(slots=True)
class UAPServiceIdList(TDRBinarySerializable):
    service_ids: custom[list[UAPSpecifyIdRouteInfo], prefixed_length[u32]]


@dataclass(slots=True)
class UAPExtInfo(TDRBinarySerializable):
    ext_num: u64
    ext_version: null_terminated_string


@dataclass(slots=True)
class UAPAckHead(TDRBinarySerializable):
    key_method: u8
    key: custom[UAPKeyReq, TDRMetadata(selector_name="key_method")]
    enc_method: u8
    compress_method: CompressionMethod
    compress_limit: u32
    keep_alive_time: u16
    heartbeat_interval: u16
    service_id_list: UAPServiceIdList
    reserved0: u32
    ext_info: custom[UAPExtInfo | None, TDRMetadata(version=2)] = None


@dataclass(slots=True)
class UAPDataUpHead(TDRBinarySerializable):
    command_id: u32
    async_id: u64
    route_flag: u8
    route_info: custom[UAPRouteInfo, TDRMetadata(selector_name="route_flag")]
    game_token: custom[null_terminated_string | None, TDRMetadata(version=2)] = None


@dataclass(slots=True)
class UAPDataDownHead(TDRBinarySerializable):
    command_id: u32
    async_id: u64
    route_flag: u8
    route_info: custom[UAPRouteInfo, TDRMetadata(selector_name="route_flag")]


@dataclass(slots=True)
class UAPCStopHead(TDRBinarySerializable):
    reserved0: u32


@dataclass(slots=True)
class UAPSStopHead(TDRBinarySerializable):
    code: u32
    error_code: u32
    connection_ip: u32
    connection_port: u32
    connection_id: null_terminated_string


@dataclass(slots=True)
class UAPHeartbeatHead(TDRBinarySerializable):
    sequence_id: u32
    timestamp: u64
    reserve0: u32
    reserve1: u32
    reserve2: u32


@dataclass(slots=True)
class UAPExtHead(TDROneofBinarySerializable):
    syn: custom[UAPSynHead | None, TDRMetadata(field_id=UAPCommand.SYN)] = None
    ack: custom[UAPAckHead | None, TDRMetadata(field_id=UAPCommand.ACK)] = None
    data_up: custom[UAPDataUpHead | None, TDRMetadata(field_id=UAPCommand.DATA_UP)] = (
        None
    )
    data_down: custom[
        UAPDataDownHead | None, TDRMetadata(field_id=UAPCommand.DATA_DOWN)
    ] = None
    cstop: custom[UAPCStopHead | None, TDRMetadata(field_id=UAPCommand.CSTOP)] = None
    sstop: custom[UAPSStopHead | None, TDRMetadata(field_id=UAPCommand.SSTOP)] = None
    heartbeat: custom[
        UAPHeartbeatHead | None, TDRMetadata(field_id=UAPCommand.HEARTBEAT)
    ] = None


@dataclass(slots=True)
class UAPBase(TDRBinarySerializable):
    magic: u16
    version: custom[u16, TDRMetadata(is_version=True)]
    command: UAPCommand
    enc_flag: u8
    compress_flag: u8
    head_length: u16
    body_length: u32


@dataclass(slots=True)
class UAPHead(TDRBinarySerializable):
    base: UAPBase
    ext: custom[UAPExtHead, TDRMetadata(selector_name="base.command")]
