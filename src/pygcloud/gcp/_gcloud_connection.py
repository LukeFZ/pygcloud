from typing import Self, Literal, ClassVar
from contextlib import AbstractAsyncContextManager
from types import TracebackType
from collections.abc import Callable
from dataclasses import dataclass
from anyio.abc import SocketStream, TaskGroup, TaskStatus
from anyio import Lock
from bier.EndianedBinaryIO import EndianedReaderIOBase, EndianedBytesIO

import hashlib
import anyio

from . import _tlv_structs
from ._cipher import Cipher, AESCipher
from ..util import Counter


@dataclass(slots=True)
class GCPMessage:
    EXPECTED_MAGIC = 0x4366
    ENDIANNESS: ClassVar[Literal[">"]] = ">"

    is_request: bool
    head: _tlv_structs.GCPHead
    body: bytes | None
    parsed_body: _tlv_structs.GCPBody | None

    @classmethod
    def read(cls, reader: EndianedReaderIOBase, is_request: bool):
        if is_request:
            req_magic = reader.read_u16()
            assert req_magic == cls.EXPECTED_MAGIC, (
                f"invalid request magic {hex(req_magic)}"
            )

        head = _tlv_structs.GCPHead.read_from(reader)

        assert head.base.magic == cls.EXPECTED_MAGIC, (
            f"invalid magic {hex(head.base.magic)}"
        )

        body = (
            reader.read_bytes(head.base.body_len) if head.base.body_len != 0 else None
        )
        return cls(is_request, head, body, None)

    @classmethod
    def from_bytes(cls, data: bytes, is_request: bool):
        with EndianedBytesIO(data, cls.ENDIANNESS) as f:
            return cls.read(f, is_request)


class GCloudGCPConnection(AbstractAsyncContextManager):
    _url: str
    _port: int

    _game_id: int
    _game_key: str

    _key_method: _tlv_structs.GCPKeyMethod
    _enc_method: _tlv_structs.GCPEncryptMethod
    _unit_id: int
    _client_type: _tlv_structs.GCPPlatformId
    _route_info: _tlv_structs.GCPRouteInfo

    _account: _tlv_structs.TSF4GAccount
    _auth_token: str
    _auth_refresh_token: str

    _connected_server_id: int

    # not currently implemented!
    _compression_method: _tlv_structs.GCPCompressMethod
    _compression_limit: int

    _cipher: Cipher | None

    _connection: SocketStream | None
    _connection_lock: Lock
    _task_group: TaskGroup

    _sequence_id: Counter

    _on_data_callback: Callable[[bytes], None] | None

    _debug: bool = False

    def __init__(self, url: str, port: int, game_id: int, game_key: str):
        self._url = url
        self._port = port

        self._game_id = game_id
        self._game_key = game_key

        self._key_method = _tlv_structs.GCPKeyMethod.NONE
        self._enc_method = _tlv_structs.GCPEncryptMethod.NONE
        self._unit_id = 2
        self._client_type = _tlv_structs.GCPPlatformId.ANDROID
        self._route_info = _tlv_structs.GCPRouteInfo(
            name_route_info=_tlv_structs.SpecifyNameRouteInfo("QueryAddrSvr")
        )

        self._account = _tlv_structs.TSF4GAccount(
            _tlv_structs.GCPAccountType.TQChatOpenId,
            3,
            _tlv_structs.TSF4GIDValue(as_string="gcloud-none-0000"),
            0,
        )
        self._auth_token = ""
        self._auth_refresh_token = ""

        self._connected_server_id = 0
        self._compression_method = _tlv_structs.GCPCompressMethod.NONE
        self._compression_limit = 0

        self._cipher = None

        self._connection = None
        self._connection_lock = Lock()

        self._sequence_id = Counter(1)

        self._on_data_callback = None

    async def __aenter__(self) -> Self:
        self._task_group = anyio.create_task_group()
        await self._task_group.__aenter__()
        await self._connect()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool | None:
        if self._connection is not None:
            await self._close_connection()
            self._task_group.cancel_scope.cancel()

        await self._task_group.__aexit__(exc_type, exc_value, traceback)
        if self._connection is not None:
            await self._connection.__aexit__(exc_type, exc_value, traceback)

    async def _receive_exactly(self, count: int) -> bytes:
        assert self._connection is not None

        remaining = count
        data = b""

        while remaining != 0:
            chunk = await self._connection.receive(remaining)
            data += chunk
            remaining -= len(chunk)

        return data

    async def _receive_message(self) -> GCPMessage:
        assert self._connection is not None

        header_part = await self._receive_exactly(5)
        with EndianedBytesIO(header_part, GCPMessage.ENDIANNESS) as reader:
            tlv_magic = reader.read_u8()
            assert tlv_magic == 0xAA or tlv_magic == 0x55, (
                f"invalid TDR TLV magic in gcloud GCP response: {hex(header_part[0])}"
            )
            header_size = reader.read_u32()

        header_data = header_part
        remaining_header_size = header_size - len(header_part)
        if remaining_header_size != 0:
            header_data += await self._receive_exactly(remaining_header_size)

        header = _tlv_structs.GCPHead.from_bytes(header_data, GCPMessage.ENDIANNESS)
        body = None
        if header.base.body_len != 0:
            body = await self._receive_exactly(header.base.body_len)

        msg = GCPMessage(False, header, body, None)
        return self._process_message(msg)

    def _process_message(self, msg: GCPMessage) -> GCPMessage:
        if msg.body is None:
            return msg

        body_decrypted = msg.head.base.encrypted == 0
        if (
            self._cipher is not None
            and (msg.head.base.encrypted == 1 or msg.is_request)
        ) and msg.body is not None:
            msg.body = self._cipher.decrypt(msg.body)
            body_decrypted = True

        if (msg.head.base.command != _tlv_structs.GCPCmd.DATA) and body_decrypted:
            msg.parsed_body = _tlv_structs.GCPBody.from_bytes(
                msg.body, GCPMessage.ENDIANNESS
            )
            msg.body = None

        if self._debug:
            print("recv", msg)

        return msg

    async def _send_message(
        self,
        command: _tlv_structs.GCPCmd,
        extend: _tlv_structs.GCPExtHead,
        body: bytes | _tlv_structs.TDRTLVBinarySerializable | None = None,
    ):
        assert self._connection is not None

        if isinstance(body, _tlv_structs.TDRTLVBinarySerializable):
            body = body.to_bytes(GCPMessage.ENDIANNESS, use_varint=True)

        if body is not None and self._cipher is not None:
            body = self._cipher.encrypt(body)

        async with self._connection_lock:
            body_len = len(body) if body is not None else 0
            sequence_id = self._sequence_id.get_next()

            head = _tlv_structs.GCPHead(
                _tlv_structs.GCPBase(
                    GCPMessage.EXPECTED_MAGIC,
                    0,
                    1,
                    command,
                    0,
                    0,
                    sequence_id,
                    0,
                    body_len,
                ),
                extend,
            )

            if self._debug:
                print("send", head)

            payload = GCPMessage.EXPECTED_MAGIC.to_bytes(2, "big") + head.to_bytes(
                GCPMessage.ENDIANNESS, use_varint=True
            )
            await self._connection.send(payload)
            if body is not None:
                await self._connection.send(body)

    async def _send_syn(self):
        syn_head = _tlv_structs.GCPSynHead(
            self._key_method,
            _tlv_structs.GCPKeyReq(none=0),
            self._enc_method,
            self._game_id,
            self._unit_id,
            self._client_type,
            self._account,
            0,
            None,
            0,
            None,
            1,
            0,
            self._route_info,
            0,
        )

        if self._route_info.name_route_info is not None:
            syn_head.route_flag = 4
        else:
            assert False, self._route_info

        await self._send_message(
            _tlv_structs.GCPCmd.SYN, _tlv_structs.GCPExtHead(syn=syn_head)
        )

    async def _send_auth_req(self, timestamp: int):
        # this doesn't seem to be verified? at least for QueryAddrSvr
        game_token_material = f"{self._game_id}HA{self._game_key}HA{timestamp}"
        game_token = hashlib.sha1(game_token_material.encode()).hexdigest()
        body = _tlv_structs.GCPAuthReqBody(
            _tlv_structs.GCPAuthType.NONE,
            game_token,
            timestamp,
            "",
            _tlv_structs.O2AuthData("", ""),
        )

        await self._send_message(
            _tlv_structs.GCPCmd.AUTH_REQ, _tlv_structs.GCPExtHead(auth_req=0), body
        )

    def _handle_ack(self, ack: _tlv_structs.GCPAckHead):
        if (
            ack.key_method == _tlv_structs.GCPKeyMethod.NONE
            and ack.enc_method == _tlv_structs.GCPEncryptMethod.NONE
        ):
            return

        self._key_method = ack.key_method
        self._enc_method = ack.enc_method

        key_data = None
        match ack.key_method:
            case _tlv_structs.GCPKeyMethod.SERVER:
                assert ack.key_info.key is not None
                key_data = ack.key_info.key.value
            case _:
                assert False, f"unsupported key method {ack}"

        match ack.enc_method:
            case _tlv_structs.GCPEncryptMethod.AES:
                self._cipher = AESCipher(key_data)
            case _:
                assert False, f"unsupported enc method {ack}"

    def _handle_auth_resp(self, auth_rsp: _tlv_structs.GCPAuthRspBody):
        self._account = auth_rsp.account
        self._auth_token = auth_rsp.atk
        self._auth_refresh_token = auth_rsp.extend

    async def _handle_sstop(self, sstop: _tlv_structs.GCPSStopBody):
        assert self._connection is not None

        await self._connection.aclose()
        self._connection = None

        raise RuntimeError(f"server closed connection: {sstop}")

    def _handle_bingo(self, bingo: _tlv_structs.GCPBingoBody):
        self._connected_server_id = bingo.relay_info.server_id
        self._compression_method = bingo.compress_method
        self._compression_limit = bingo.compress_limit

    def _handle_route_change(self, route_change: _tlv_structs.GCPRouteChangeBody):
        self._connected_server_id = route_change.server_id

    def _handle_data(self, data: bytes):
        if self._on_data_callback is not None:
            self._on_data_callback(data)

    async def _connect(self):
        assert self._connection is None, "already connected"

        self._connection = await anyio.connect_tcp(self._url, self._port)
        await self._connection.__aenter__()

        await self._send_syn()
        ack = await self._receive_message()
        assert (
            ack.head.base.command == _tlv_structs.GCPCmd.ACK
            and ack.head.extend.ack is not None
        ), f"invalid message for ack received: {ack}"
        self._handle_ack(ack.head.extend.ack)

        await self._send_auth_req(ack.head.base.timestamp)
        auth_resp = await self._receive_message()
        assert (
            auth_resp.head.base.command == _tlv_structs.GCPCmd.AUTH_RESP
            and auth_resp.parsed_body is not None
            and auth_resp.parsed_body.auth_resp is not None
        ), f"invalid message for auth resp received: {auth_resp}"
        self._handle_auth_resp(auth_resp.parsed_body.auth_resp)

        bingo = await self._receive_message()
        assert (
            bingo.head.base.command == _tlv_structs.GCPCmd.BINGO
            and bingo.parsed_body is not None
            and bingo.parsed_body.bingo is not None
        ), f"invalid message for bingo received: {bingo}"
        self._handle_bingo(bingo.parsed_body.bingo)

        await self._task_group.start(self._receive_loop)

    async def _receive_loop(
        self, *, task_status: TaskStatus[None] = anyio.TASK_STATUS_IGNORED
    ):
        task_status.started()

        while self._connection is not None:
            msg = await self._receive_message()
            match msg.head.base.command:
                case _tlv_structs.GCPCmd.SSTOP:
                    assert (
                        msg.parsed_body is not None
                        and msg.parsed_body.sstop is not None
                    ), msg
                    await self._handle_sstop(msg.parsed_body.sstop)
                case _tlv_structs.GCPCmd.ROUTE_CHANGE:
                    assert (
                        msg.parsed_body is not None
                        and msg.parsed_body.route_change is not None
                    ), msg
                    self._handle_route_change(msg.parsed_body.route_change)
                case _tlv_structs.GCPCmd.AUTH_REFRESH_NOTIFY:
                    assert False, f"got unsupported auth refresh in gcloud gcp: {msg}"
                case _tlv_structs.GCPCmd.DATA:
                    assert msg.head.extend.data is not None and msg.body is not None, (
                        msg
                    )
                    self._handle_data(msg.body)

    async def _close_connection(self):
        await self._send_message(
            _tlv_structs.GCPCmd.CSTOP, _tlv_structs.GCPExtHead(cstop=0)
        )

    async def send_with_route(
        self,
        route_info: _tlv_structs.SpecifyNameRouteInfo
        | _tlv_structs.SpecifyServerRouteInfo
        | _tlv_structs.SpecifyZoneRouteInfo
        | None,
        data: bytes,
    ) -> None:
        data_head = _tlv_structs.GCPDataHead(0, 0, 0, _tlv_structs.GCPRouteInfo())
        match route_info:
            case _tlv_structs.SpecifyZoneRouteInfo():
                data_head.route_flag = 1
                data_head.route_info.zone_route_info = route_info
            case _tlv_structs.SpecifyServerRouteInfo():
                data_head.route_flag = 2
                data_head.route_info.server_route_info = route_info
            case None:
                data_head.route_flag = 3
                data_head.route_info.login_position = 0
            case _tlv_structs.SpecifyNameRouteInfo():
                data_head.route_flag = 4
                data_head.route_info.name_route_info = route_info
            case _:
                assert False, route_info

        message_id = self._sequence_id.get_current()
        payload = message_id.to_bytes(4, "big") + data

        await self._send_message(
            _tlv_structs.GCPCmd.DATA, _tlv_structs.GCPExtHead(data=data_head), payload
        )

    # used for pebble
    # TODO: consider moving this into the pebble module and making a transport wrapper?
    async def send(self, data: bytes):
        return await self.send_with_route(None, data)

    def set_on_data_callback(self, callback: Callable[[bytes], None]):
        assert self._on_data_callback is None, "tried to set callback multiple times"
        self._on_data_callback = callback
