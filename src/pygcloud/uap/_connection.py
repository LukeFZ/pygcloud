from typing import Self, ClassVar, Literal
from types import TracebackType
from anyio.abc import SocketStream, TaskGroup, TaskStatus
from anyio import Lock
from dataclasses import dataclass
from contextlib import AbstractAsyncContextManager

from ._structs import (
    UAPHead,
    UAPBase,
    UAPHeartbeatHead,
    UAPCommand,
    UAPKeyReq,
    UAPAckHead,
    UAPCStopHead,
    UAPSStopHead,
    PlatformID,
    ChannelID,
    UAPSpecifyIdRouteInfo,
    UAPSpecifyNameRouteInfo,
    UAPSpecifyNameDataRouteInfo,
    UAPDataUpHead,
    UAPDataDownHead,
    UAPRouteInfo,
    UAPAccount,
    UAPExtHead,
    UAPSynHead,
    CompressionMethod,
)
from ..util import Counter, FutureStorage

import anyio
import time


@dataclass(frozen=True)
class UAPMessage:
    header: UAPHead
    data: bytes


class UAPConnection(AbstractAsyncContextManager):
    _UAP_BASE_SIZE = 14
    _UAP_MAGIC = 0x2255
    _UAP_ENDIANNESS: ClassVar[Literal[">"]] = ">"
    _UAP_VERSION = 2

    _url: str
    _port: int

    _game_id: int
    _game_token: str

    _client_type: PlatformID
    _client_data: str

    _account: UAPAccount

    _connection: SocketStream | None
    _connection_lock: Lock

    _sequence_id: Counter
    _heartbeat_interval: int

    _service_id_list: list[UAPSpecifyIdRouteInfo]

    # not fully implemented, not like I know of any service that uses compression anyways
    _compression_method: CompressionMethod
    _compression_threshold: int

    _current_async_id: Counter
    _inflight_async_requests: FutureStorage

    _task_group: TaskGroup

    def __init__(self, url: str, port: int, game_id: int):
        self._url = url
        self._port = port

        self._game_id = game_id
        self._game_token = ""

        self._client_type = PlatformID.ANDROID
        self._client_data = ""

        self._account = UAPAccount(ChannelID.NONE, "")

        self._connection = None
        self._connection_lock = Lock()

        self._sequence_id = Counter(1)
        self._heartbeat_interval = 5

        self._service_id_list = []

        self._compression_method = CompressionMethod.NONE
        self._compression_threshold = 0

        self._current_async_id = Counter(2)
        self._inflight_async_requests = FutureStorage()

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

    async def _receive_command(self) -> UAPMessage:
        assert self._connection is not None

        msg = await self._receive_exactly(self._UAP_BASE_SIZE)

        base = UAPBase.from_bytes(msg, self._UAP_ENDIANNESS)
        if base.magic != self._UAP_MAGIC:
            raise RuntimeError("Invalid UAP message magic.")

        header_data = msg
        remaining_header = base.head_length - self._UAP_BASE_SIZE
        if remaining_header != 0:
            header_data += await self._receive_exactly(remaining_header)

        header = UAPHead.from_bytes(header_data, self._UAP_ENDIANNESS)

        data = (
            await self._receive_exactly(header.base.body_length)
            if header.base.body_length > 0
            else b""
        )

        return UAPMessage(header, data)

    @staticmethod
    def _compress_body(data: bytes, method: CompressionMethod) -> bytes:
        import zlib
        import lz4.block

        match method:
            case CompressionMethod.ZLIB:
                return zlib.compress(data)
            case CompressionMethod.LZ4:
                assert False, "uap lz4 needs to be tested"
                return lz4.block.compress(data)
            case _:
                assert False, method

    async def _send_command(
        self,
        command: UAPCommand,
        ext_header: UAPExtHead,
        body: bytes = b"",
    ):
        assert self._connection is not None

        ext_header_data = ext_header.to_bytes(self._UAP_ENDIANNESS)

        is_compressed = False
        if (
            self._compression_method != CompressionMethod.NONE
            and len(body) >= self._compression_threshold
        ):
            is_compressed = True
            body = self._compress_body(body, self._compression_method)

        base = UAPBase(
            self._UAP_MAGIC,
            2,
            command,
            0,
            int(is_compressed),
            self._UAP_BASE_SIZE + len(ext_header_data),
            len(body),
        )
        base_data = base.to_bytes(self._UAP_ENDIANNESS)

        async with self._connection_lock:
            self._sequence_id.get_next()  # this is always incremented
            await self._connection.send(base_data + ext_header_data + body)

    async def _handle_ack(self, msg: UAPMessage):
        ack = msg.header.ext.ack
        assert isinstance(ack, UAPAckHead)

        self._service_id_list = ack.service_id_list.service_ids
        self._heartbeat_interval = ack.heartbeat_interval
        self._compression_method = ack.compress_method
        self._compression_threshold = ack.compress_limit

    async def _handle_data_down(self, msg: UAPMessage):
        data_down = msg.header.ext.data_down
        assert isinstance(data_down, UAPDataDownHead)

        self._inflight_async_requests.signal(data_down.async_id, msg.data)

    async def _handle_sstop(self, msg: UAPMessage):
        assert self._connection is not None

        sstop = msg.header.ext.sstop
        assert isinstance(sstop, UAPSStopHead)

        await self._connection.aclose()
        self._connection = None

        raise RuntimeError(f"Server closed connection: {sstop}")

    async def _connect(self):
        assert self._connection is None, "already connected"

        self._connection = await anyio.connect_tcp(self._url, self._port)
        await self._connection.__aenter__()
        await self._send_syn()

        ack = await self._receive_command()
        await self._handle_ack(ack)

        await self._task_group.start(self._receive_loop)
        await self._task_group.start(self._heartbeat_loop)

    async def _receive_loop(
        self, *, task_status: TaskStatus[None] = anyio.TASK_STATUS_IGNORED
    ):
        task_status.started()

        while self._connection is not None:
            msg = await self._receive_command()
            match msg.header.base.command:
                case UAPCommand.ACK:
                    await self._handle_ack(msg)
                case UAPCommand.DATA_DOWN:
                    await self._handle_data_down(msg)
                case UAPCommand.SSTOP:
                    await self._handle_sstop(msg)
                case UAPCommand.HEARTBEAT:
                    pass
                case _:
                    raise RuntimeError(
                        f"UAP server send invalid command {msg.header.base.command}"
                    )

    async def _heartbeat_loop(
        self, *, task_status: TaskStatus[None] = anyio.TASK_STATUS_IGNORED
    ):
        task_status.started()

        while self._connection is not None:
            await self._send_heartbeat()
            await anyio.sleep(self._heartbeat_interval)

    async def _send_heartbeat(self):
        heartbeat = UAPHeartbeatHead(
            self._sequence_id.get_current(), time.time_ns(), 0, 0, 0
        )

        await self._send_command(UAPCommand.HEARTBEAT, UAPExtHead(heartbeat=heartbeat))

    async def _send_syn(self):
        syn = UAPSynHead(
            0,
            UAPKeyReq(None),
            self._game_id,
            self._client_type,
            self._account,
            0,
            0,
            self._client_data,
        )
        await self._send_command(UAPCommand.SYN, UAPExtHead(syn=syn))

    async def _close_connection(self):
        assert self._connection is not None

        cstop = UAPCStopHead(0)
        await self._send_command(UAPCommand.CSTOP, UAPExtHead(cstop=cstop))

    async def invoke_command(
        self,
        route: UAPSpecifyIdRouteInfo
        | UAPSpecifyNameRouteInfo
        | UAPSpecifyNameDataRouteInfo,
        command_id: int,
        data: bytes = b"",
        game_token: str = "",
    ) -> bytes:
        async_id = self._current_async_id.get_next()
        data_up = UAPDataUpHead(command_id, async_id, 0, UAPRouteInfo(), game_token)

        match route:
            case UAPSpecifyIdRouteInfo():
                data_up.route_flag = 1
                data_up.route_info.specify_id = route
            case UAPSpecifyNameRouteInfo():
                data_up.route_flag = 2
                data_up.route_info.specify_name = route
            case UAPSpecifyNameDataRouteInfo():
                data_up.route_flag = 3
                data_up.route_info.specify_name_data = route

        self._inflight_async_requests.create(async_id)
        await self._send_command(
            UAPCommand.DATA_UP,
            UAPExtHead(data_up=data_up),
            self._sequence_id.get_current().to_bytes(4, "big") + data,
        )

        return await self._inflight_async_requests.wait_for(async_id)
