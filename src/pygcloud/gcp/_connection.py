from typing import Self, Literal, ClassVar
from contextlib import AbstractAsyncContextManager
from types import TracebackType
from dataclasses import dataclass
from anyio.abc import SocketStream, TaskGroup, TaskStatus
from anyio import Lock
from bier.EndianedBinaryIO import EndianedReaderIOBase, EndianedBytesIO

import anyio

from ._cipher import Cipher, AESCipher
from ..util import Counter
from ..tdr import TDRBinarySerializable

from ._structs import (
    TGCPRouteInfo,
    TSF4GAccount,
    TGCPSynHead,
    TGCPKeyReq,
    TSF4GSmallAccount,
    TGCPExtHead,
    TGCPAuthReqBody,
    TGCPAuthReqContent,
    TSF4GAuthAppId,
    TSF4GAuthData,
    SpecifyNameRouteInfo,
    SpecifyServerRouteInfo,
    SpecifyZoneRouteInfo,
    TGCPHead,
    TGCPBody,
    TSF4GIDValue,
    TGCPBase,
    TGCPAckHead,
    TGCPAuthRspBody,
    TGCPSStopBody,
    TGCPBingoBody,
    TGCPRouteChangeBody,
    TGCPDataHead,
)

from ._tlv_structs import (
    GCPKeyMethod,
    GCPEncryptMethod,
    GCPCompressMethod,
    GCPAccountType,
    GCPCmd,
    GCPAuthType,
    GCPPlatformId,
)


@dataclass(slots=True)
class TGCPMessage:
    EXPECTED_MAGIC = 0x3366
    ENDIANNESS: ClassVar[Literal[">"]] = ">"

    head: TGCPHead
    body: bytes | None
    parsed_body: TGCPBody | None

    @classmethod
    def read(cls, reader: EndianedReaderIOBase) -> Self:
        head = TGCPHead.read_from(reader)

        assert head.base.magic == cls.EXPECTED_MAGIC, (
            f"invalid magic {hex(head.base.magic)}"
        )

        body = (
            reader.read_bytes(head.base.body_len) if head.base.body_len != 0 else None
        )
        return cls(head, body, None)

    @classmethod
    def from_bytes(cls, data: bytes) -> Self:
        with EndianedBytesIO(data, cls.ENDIANNESS) as f:
            return cls.read(f)


# TODO: Look into unifying this with the gcloud client, they are a bit different (esp. structs) but a lot of the logic is still similar/identical
class TGCPConnection(AbstractAsyncContextManager):
    _CURRENT_HEAD_VERSION: ClassVar[int] = 11
    _CURRENT_BODY_VERSION: ClassVar[int] = 12
    _BASE_HEAD_SIZE: ClassVar[int] = len(
        TGCPBase(0, 0, 0, GCPCmd.NONE, 0, 0, 0, 0).to_bytes()
    )

    _url: str
    _port: int

    _game_id: int
    _game_key: str

    _service_id: int

    _key_method: GCPKeyMethod
    _enc_method: GCPEncryptMethod
    _client_type: GCPPlatformId
    _route_info: TGCPRouteInfo
    _syn_reserved: int

    _account: TSF4GAccount
    _auth_token: str
    _auth_refresh_token: str

    _connected_server_id: int

    # not currently implemented!
    _compression_method: GCPCompressMethod
    _compression_limit: int

    _cipher: Cipher | None

    _connection: SocketStream | None
    _connection_lock: Lock
    _task_group: TaskGroup

    _sequence_id: Counter

    _debug: bool = False

    def __init__(
        self,
        url: str,
        port: int,
        service_id: int,
        key_method: GCPKeyMethod = GCPKeyMethod.NONE,
        enc_method: GCPEncryptMethod = GCPEncryptMethod.NONE,
        platform_id: GCPPlatformId = GCPPlatformId.PC,
        reserved: int = 0,
    ):
        self._url = url
        self._port = port

        self._service_id = service_id

        self._key_method = key_method
        self._enc_method = enc_method
        self._client_type = platform_id
        self._route_info = TGCPRouteInfo()
        self._syn_reserved = reserved

        self._account = TSF4GAccount(
            GCPAccountType.TQChatOpenId,
            3,
            TSF4GIDValue(as_string="gcloud-none-0000"),
            0,
        )
        self._auth_token = ""
        self._auth_refresh_token = ""

        self._connected_server_id = 0
        self._compression_method = GCPCompressMethod.NONE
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

    async def _receive_message(self) -> TGCPMessage:
        assert self._connection is not None

        header_part = await self._receive_exactly(self._BASE_HEAD_SIZE)
        base = TGCPBase.from_bytes(header_part, TGCPMessage.ENDIANNESS)

        header_data = header_part
        remaining_header_size = base.head_len - len(header_part)
        if remaining_header_size != 0:
            header_data += await self._receive_exactly(remaining_header_size)

        header = TGCPHead.from_bytes(header_data, TGCPMessage.ENDIANNESS)

        body = None
        if header.base.body_len != 0:
            body = await self._receive_exactly(header.base.body_len)

        msg = TGCPMessage(header, body, None)
        return self._process_message(msg)

    def _process_message(self, msg: TGCPMessage) -> TGCPMessage:
        if msg.body is None:
            return msg

        body_decrypted = msg.head.base.encrypted == 0
        if (
            self._cipher is not None and msg.head.base.encrypted == 1
        ) and msg.body is not None:
            msg.body = self._cipher.decrypt(msg.body)
            body_decrypted = True

        if (msg.head.base.command != GCPCmd.DATA) and body_decrypted:
            msg.parsed_body = TGCPBody.from_bytes(msg.body, TGCPMessage.ENDIANNESS)
            msg.body = None

        if self._debug:
            print("recv", msg)

        return msg

    async def _send_message(
        self,
        command: GCPCmd,
        extend: TGCPExtHead,
        body: bytes | TDRBinarySerializable | None = None,
    ):
        assert self._connection is not None

        if isinstance(body, TDRBinarySerializable):
            body = body.to_bytes(TGCPMessage.ENDIANNESS)

        encrypted = False
        if body is not None and self._cipher is not None:
            body = self._cipher.encrypt(body)
            encrypted = True

        async with self._connection_lock:
            body_len = len(body) if body is not None else 0
            sequence_id = self._sequence_id.get_next()

            extend_payload = extend.to_bytes(TGCPMessage.ENDIANNESS)
            base = TGCPBase(
                TGCPMessage.EXPECTED_MAGIC,
                self._CURRENT_HEAD_VERSION,
                self._CURRENT_BODY_VERSION,
                command,
                int(encrypted),
                sequence_id,
                self._BASE_HEAD_SIZE + len(extend_payload),
                body_len,
            )

            if self._debug:
                print("send", TGCPHead(base, extend))

            await self._connection.send(base.to_bytes(TGCPMessage.ENDIANNESS))
            await self._connection.send(extend_payload)

            if body is not None:
                await self._connection.send(body)

    async def _send_syn(self):
        syn_head = TGCPSynHead(
            self._key_method,
            TGCPKeyReq(),
            self._enc_method,
            self._service_id,
            self._client_type,
            TSF4GSmallAccount(
                self._account.type, self._account.format, self._account.value
            ),
            0,
            0,
            0,
            None,
            0,
            None,
            GCPCompressMethod.ZLIB
            + 1,  # think this is the amount of supported methods instead of a bool
            0,
            self._route_info,
            self._syn_reserved,
            "",
        )

        if self._route_info.name_route_info is not None:
            syn_head.route_flag = 4
        else:
            assert False, self._route_info

        await self._send_message(GCPCmd.SYN, TGCPExtHead(syn=syn_head))

    async def _send_auth_req(self):
        body = TGCPAuthReqBody(
            TGCPAuthReqContent(
                GCPAuthType.NONE, TSF4GAuthAppId(b""), TSF4GAuthData(b"")
            ),
            b"",
        )

        await self._send_message(GCPCmd.AUTH_REQ, TGCPExtHead(), body)

    def _handle_ack(self, ack: TGCPAckHead):
        if ack.key_method == GCPKeyMethod.NONE:
            return

        self._key_method = ack.key_method

        key_data = None
        match self._key_method:
            case GCPKeyMethod.SERVER:
                assert ack.key_info.key is not None
                key_data = ack.key_info.key.value
            case _:
                assert False, f"unsupported key method {ack}"

        match self._enc_method:
            case GCPEncryptMethod.AES:
                self._cipher = AESCipher(key_data)
            case _:
                assert False, f"unsupported enc method {ack}"

    def _handle_auth_resp(self, auth_rsp: TGCPAuthRspBody):
        self._account = auth_rsp.account
        self._auth_token = auth_rsp.atk
        self._auth_refresh_token = auth_rsp.rtk

    async def _handle_sstop(self, sstop: TGCPSStopBody):
        assert self._connection is not None

        await self._connection.aclose()
        self._connection = None

        raise RuntimeError(f"server closed connection: {sstop}")

    def _handle_bingo(self, bingo: TGCPBingoBody):
        self._connected_server_id = bingo.relay_info.server_id
        self._compression_method = bingo.compress_method
        self._compression_limit = bingo.compress_limit

    def _handle_route_change(self, route_change: TGCPRouteChangeBody):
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
            ack.head.base.command == GCPCmd.ACK and ack.head.extend.ack is not None
        ), f"invalid message for ack received: {ack}"
        self._handle_ack(ack.head.extend.ack)

        await self._send_auth_req()
        auth_resp = await self._receive_message()
        assert (
            auth_resp.head.base.command == GCPCmd.AUTH_RESP
            and auth_resp.parsed_body is not None
            and auth_resp.parsed_body.auth_resp is not None
        ), f"invalid message for auth resp received: {auth_resp}"
        self._handle_auth_resp(auth_resp.parsed_body.auth_resp)

        bingo = await self._receive_message()
        assert (
            bingo.head.base.command == GCPCmd.BINGO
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
                case GCPCmd.SSTOP:
                    assert (
                        msg.parsed_body is not None
                        and msg.parsed_body.sstop is not None
                    ), msg
                    await self._handle_sstop(msg.parsed_body.sstop)
                case GCPCmd.ROUTE_CHANGE:
                    assert (
                        msg.parsed_body is not None
                        and msg.parsed_body.route_change is not None
                    ), msg
                    self._handle_route_change(msg.parsed_body.route_change)
                case GCPCmd.AUTH_REFRESH_NOTIFY:
                    assert False, f"got unsupported auth refresh in gcp: {msg}"
                case GCPCmd.DATA:
                    assert msg.head.extend.data is not None and msg.body is not None, (
                        msg
                    )
                    self._handle_data(msg.body)

    async def _close_connection(self):
        await self._send_message(GCPCmd.CSTOP, TGCPExtHead())

    async def send_with_route(
        self,
        route_info: SpecifyNameRouteInfo
        | SpecifyServerRouteInfo
        | SpecifyZoneRouteInfo
        | None,
        data: bytes,
    ) -> None:
        data_head = TGCPDataHead(0, 0, 0, TGCPRouteInfo(), [])
        match route_info:
            case SpecifyZoneRouteInfo():
                data_head.route_flag = 1
                data_head.route_info.zone_route_info = route_info
            case SpecifyServerRouteInfo():
                data_head.route_flag = 2
                data_head.route_info.server_route_info = route_info
            case None:
                data_head.route_flag = 3
            case SpecifyNameRouteInfo():
                data_head.route_flag = 5
                data_head.route_info.name_route_info = route_info
            case _:
                assert False, route_info

        message_id = self._sequence_id.get_current()
        payload = message_id.to_bytes(4, "big") + data

        await self._send_message(GCPCmd.DATA, TGCPExtHead(data=data_head), payload)
