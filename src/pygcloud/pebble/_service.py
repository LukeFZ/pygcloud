from enum import Enum
from typing import TYPE_CHECKING, ClassVar, Protocol, Self, Literal
from dataclasses import dataclass
from abc import ABC
from collections.abc import Callable

from bier.serialization import (
    i32,
    BinarySerializable,
    prefixed_length,
    u32,
    i64,
    u8,
    SerializationContext,
)
from bier.EndianedBinaryIO import (
    EndianedReaderIOBase,
    EndianedWriterIOBase,
    EndianedBytesIO,
)

if TYPE_CHECKING:
    from typing import Annotated as custom
else:
    from bier.serialization import custom

from ._serialization import PebbleSerializable
from ..util import Counter, FutureStorage


class ExceptionType(i32, Enum):
    UNKNOWN = 0
    UNKNOWN_METHOD = 1
    INVALID_MESSAGE_TYPE = 2
    WRONG_METHOD_NAME = 3
    BAD_SEQUENCE_ID = 4  # client only
    MISSING_RESULT = 5  # client only
    INTERNAL_ERROR = 6  # client only?
    PROTOCOL_ERROR = 7
    INVALID_TRAMSFORM = 8  # unused?
    INVALID_PROTOCOL = 9  # unused?
    UNSUPPORTED_CLIENT_TYPE = 10  # unused?


# ruff: disable[F821]


class ApplicationException(PebbleSerializable):
    message: custom[str, {"field_id": 1}]
    type: custom[ExceptionType, {"field_id": 2}]


# ruff: enable[F821]


class MessageType(u8, Enum):
    CALL = 1
    REPLY = 2
    EXCEPTION = 3
    ONEWAY = 4


@dataclass(slots=True)
class MessageHeader(BinarySerializable):
    method_name: custom[str, prefixed_length[u32]]
    message_type: MessageType
    sequence_id: i64


@dataclass(frozen=True)
class Message[T: PebbleSerializable]:
    header: MessageHeader
    value: T

    @classmethod
    def read_from(cls, reader: EndianedReaderIOBase, payload_type: type[T]):
        header = MessageHeader.read_from(reader)
        payload = payload_type.read_from(reader)
        return cls(header, payload)

    @classmethod
    def from_bytes(cls, data: bytes, payload_type: type[T]):
        with EndianedBytesIO(data, ">") as reader:
            return cls.read_from(reader, payload_type)

    def write_to(self, writer: EndianedWriterIOBase):
        return self.header.write_to(writer) + self.value.write_to(writer)

    def to_bytes(self):
        with EndianedBytesIO(endian=">") as writer:
            self.write_to(writer)
            return writer.getvalue()


class PebbleResult[T](Protocol):
    success: T | None

    @classmethod
    def read_from(
        cls, reader: EndianedReaderIOBase, context: SerializationContext | None = None
    ) -> Self: ...


class PebbleTransport(Protocol):
    async def send(self, data: bytes): ...
    def set_on_data_callback(self, callback: Callable[[bytes], None]): ...


class PebbleService(ABC):
    SERVICE_NAME: ClassVar[str]

    _ENDIANNESS: ClassVar[Literal[">"]] = ">"

    _transport: PebbleTransport

    _sequence_id: Counter
    _inflight_async_requests: FutureStorage[int, bytes]

    _debug: bool = True

    def __init__(self, transport: PebbleTransport):
        self._transport = transport
        self._transport.set_on_data_callback(self._on_data_received)

        self._sequence_id = Counter()
        self._inflight_async_requests = FutureStorage()

    def _on_data_received(self, data: bytes):
        if self._debug:
            print("got data", data.hex())

        hdr = MessageHeader.from_bytes(data, self._ENDIANNESS)
        self._inflight_async_requests.signal(hdr.sequence_id, data)

    def _build_header(self, method_name: str, message_type: MessageType):
        sequence_id = self._sequence_id.get_next()
        return MessageHeader(method_name, message_type, sequence_id)

    async def _invoke[T: PebbleSerializable](
        self,
        method_name: str,
        arguments: PebbleSerializable,
        result_type: type[PebbleResult[T]],
    ):
        hdr = self._build_header(f"{self.SERVICE_NAME}:{method_name}", MessageType.CALL)
        msg = Message(hdr, arguments)
        msg_bytes = msg.to_bytes()

        if self._debug:
            print(Message.from_bytes(msg_bytes, type(arguments)))

        self._inflight_async_requests.create(hdr.sequence_id)
        await self._transport.send(msg_bytes)
        response = await self._inflight_async_requests.wait_for(hdr.sequence_id)

        with EndianedBytesIO(response, self._ENDIANNESS) as reader:
            response_header = MessageHeader.read_from(reader)
            if response_header.message_type == MessageType.EXCEPTION:
                exception = ApplicationException.read_from(reader)
                raise RuntimeError(f"unknown pebble rpc exception: {exception}")

            assert response_header.message_type == MessageType.REPLY, response_header
            response = result_type.read_from(reader)
            if response.success is None:
                raise RuntimeError(f"pebble rpc exception: {response}")

            return response.success
