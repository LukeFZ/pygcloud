from enum import Enum
from dataclasses import dataclass
from typing import ClassVar, Literal, TypedDict, cast, NotRequired

from bier.serialization import (
    varint,
    BinarySerializable,
    SerializationContext,
    ClassNode,
    custom_root_node,
    TypeNode,
    custom,
    prefixed_length,
    u32,
)
from bier.EndianedBinaryIO import (
    EndianedReaderIOBase,
    EndianedWriterIOBase,
    EndianedBytesIO,
)
from bier.serialization.TypeNode import (
    U8Node,
    U16Node,
    U32Node,
    U64Node,
    I8Node,
    I16Node,
    I32Node,
    I64Node,
    StructNode,
    EnumNode,
    StringNode,
    BytesNode,
)


class TDRTLVTypeId(varint, Enum):
    VARINT = 0
    ONE_BYTE = 1
    TWO_BYTE = 2
    FOUR_BYTE = 3
    EIGHT_BYTE = 4
    LENGTH_DELIMITED = 5

    def can_be_converted_to_varint(self):
        return self in [
            TDRTLVTypeId.TWO_BYTE,
            TDRTLVTypeId.FOUR_BYTE,
            TDRTLVTypeId.EIGHT_BYTE,
        ]


@dataclass(slots=True)
class TDRTLVTag(BinarySerializable):
    id: int
    type_id: TDRTLVTypeId

    @classmethod
    def read_from(
        cls, reader: EndianedReaderIOBase, context: SerializationContext | None = None
    ):
        value = reader.read_varint()
        return cls(value >> 4, TDRTLVTypeId(value & 0b1111))

    def write_to(
        self, writer: EndianedWriterIOBase, context: SerializationContext | None = None
    ):
        return writer.write_varint((self.id << 4) | self.type_id.value)


class TDRSettings:
    USE_VARINT: ClassVar[str] = "__tdr_use_varint"

    SELECTOR_ID: ClassVar[str] = "__tdr_selector_id"
    IS_NESTED: ClassVar[str] = "__tdr_is_nested"

    VERSION: ClassVar[str] = "__tdr_version"


class TDRMetadata(TypedDict):
    field_id: NotRequired[int]
    version: NotRequired[int]
    selector_name: NotRequired[str]
    is_version: NotRequired[bool]
    optional_flag: NotRequired[str]


@dataclass(frozen=True)
class TDRClassNode[T](ClassNode[T]):
    _MAGIC_VARINT: ClassVar[int] = 0xAA
    _MAGIC_NOVARINT: ClassVar[int] = 0x55

    def _read_oneof(
        self,
        reader: EndianedReaderIOBase,
        context: SerializationContext,
        selector_name: str,
        node: TypeNode,
    ):
        if "." in selector_name:
            chain = selector_name.split(".")
            selector_id = context.state[chain[0]]
            for chain_element in chain[1:]:
                selector_id = getattr(selector_id, chain_element)
        else:
            selector_id = context.state[selector_name]

        if selector_id == 0:
            return None

        context.settings[TDRSettings.SELECTOR_ID] = selector_id

        read_value = node.read_from(reader, context)
        # the oneof node removes it from the settings

        return read_value

    def read_from(self, reader: EndianedReaderIOBase, context: SerializationContext):
        read_context = context.fork(state={})
        version = read_context.settings.get(TDRSettings.VERSION, None)

        for member in self.members:
            meta = cast(TDRMetadata, member.metadata)
            if (
                version is not None
                and (field_version := meta.get("version", None)) is not None
                and version <= field_version
            ):
                read_context.state[member.name] = None
                continue

            if (optional_name := meta.get("optional_flag", None)) is not None:
                flag: int = read_context.state[optional_name]
                if flag == 0:
                    read_context.state[member.name] = None
                    continue

                assert flag == 1, ("read invalid optional flag", optional_name, flag)

            if (selector_name := meta.get("selector_name", None)) is not None:
                read_context.state[member.name] = self._read_oneof(
                    reader, read_context, selector_name, member.node
                )
                continue

            read_context.state[member.name] = member.node.read_from(
                reader, read_context
            )
            if version is None and meta.get("is_version", False):
                version = read_context.state[member.name]
                read_context.settings[TDRSettings.VERSION] = version

        value = self.call(read_context.state)

        return value

    def write_to(
        self, value: T, writer: EndianedWriterIOBase, context: SerializationContext
    ):
        write_context = context.fork(state=value)
        size = 0

        for member in self.members:
            meta = cast(TDRMetadata, member.metadata)
            field_value: object | None = getattr(value, member.name)

            if (optional_name := meta.get("optional_flag", None)) is not None:
                flag: int = getattr(value, optional_name)

                if flag == 0:
                    assert field_value is None, (
                        "optional flag unset but value present?",
                        optional_name,
                    )
                    continue

                assert flag == 1, ("invalid optional flag", optional_name, flag)

            size += member.node.write_to(field_value, writer, write_context)

        return size


@dataclass(frozen=True)
class TDROneofClassNode[T](ClassNode[T]):
    def read_from(self, reader: EndianedReaderIOBase, context: SerializationContext):
        read_context = context.fork(state={})

        selector_id = read_context.settings[TDRSettings.SELECTOR_ID]
        del read_context.settings[TDRSettings.SELECTOR_ID]

        for member in self.members:
            meta = cast(TDRMetadata, member.metadata)
            read_context.state[member.name] = (
                member.node.read_from(reader, read_context)
                if meta["field_id"] == selector_id
                else None
            )

        return self.call(read_context.state)

    def write_to(
        self, value: T, writer: EndianedWriterIOBase, context: SerializationContext
    ):
        size = 0
        write_context = context.fork(state={})

        for member in self.members:
            if (field_val := getattr(value, member.name)) is not None:
                size += member.node.write_to(field_val, writer, write_context)
                break

        return 0


@dataclass(frozen=True)
class TDRTLVClassNode[T](ClassNode[T]):
    _MAGIC_VARINT: ClassVar[int] = 0xAA
    _MAGIC_NOVARINT: ClassVar[int] = 0x55

    @classmethod
    def _get_type_id_for_node(cls, node: TypeNode):
        match node:
            case U8Node() | I8Node():
                return TDRTLVTypeId.ONE_BYTE
            case U16Node() | I16Node():
                return TDRTLVTypeId.TWO_BYTE
            case U32Node() | I32Node():
                return TDRTLVTypeId.FOUR_BYTE
            case U64Node() | I64Node():
                return TDRTLVTypeId.EIGHT_BYTE
            case StringNode() | BytesNode() | StructNode():
                return TDRTLVTypeId.LENGTH_DELIMITED
            case EnumNode(value_node=actual_node):
                return cls._get_type_id_for_node(actual_node)
            case _:
                assert False, f"Type node {node} has no TDRTLVTypeId"

    @staticmethod
    def _get_is_signed_for_node(node: TypeNode):
        return type(node) in [I8Node, I16Node, I32Node, I64Node]

    def read_from(self, reader: EndianedReaderIOBase, context: SerializationContext):
        field_id_map = {
            cast(TDRMetadata, member.metadata)["field_id"]: member
            for member in self.members
        }

        if not context.settings.get(TDRSettings.IS_NESTED, False):
            start_position = reader.tell()

            magic = reader.read_u8()
            match magic:
                case self._MAGIC_VARINT:
                    context.settings[TDRSettings.USE_VARINT] = True
                case self._MAGIC_NOVARINT:
                    context.settings[TDRSettings.USE_VARINT] = False
                case _:
                    assert False, f"Invalid GCP TLV magic: {hex(magic)}"

            context.settings[TDRSettings.IS_NESTED] = True
            is_initial_class = True

            message_length = reader.read_u32()
        else:
            is_initial_class = False

            message_length = reader.read_u32()
            start_position = reader.tell()

        use_varint = context.settings[TDRSettings.USE_VARINT]

        read_context = context.fork(state={})
        while reader.tell() != start_position + message_length:
            field_tag = TDRTLVTag.read_from(reader, read_context)
            field = field_id_map[field_tag.id]
            field_name = field.name
            field_node = field.node

            expected_type_id = self._get_type_id_for_node(field_node)
            if use_varint and expected_type_id.can_be_converted_to_varint():
                expected_type_id = TDRTLVTypeId.VARINT

            assert field_tag.type_id == expected_type_id, (
                f"Mismatched type ID {field_tag} for member {field_name} in {self.call.__class__}"
            )

            if expected_type_id == TDRTLVTypeId.VARINT:
                read_value = reader.read_varint()
            else:
                read_value = field_node.read_from(reader, read_context)

            if isinstance(field_node, EnumNode):
                read_value = field_node.clz(read_value)

            read_context.state[field_name] = read_value

        if is_initial_class:
            del context.settings[TDRSettings.IS_NESTED]
            del context.settings[TDRSettings.USE_VARINT]

        for member in self.members:
            if member.name not in read_context.state:
                read_context.state[member.name] = None

        return self.call(read_context.state)

    def write_to(
        self, value: T, writer: EndianedWriterIOBase, context: SerializationContext
    ):
        size = 0

        use_varints = context.settings.get(TDRSettings.USE_VARINT, True)

        is_initial_class = False
        header_size = 0
        if not context.settings.get(TDRSettings.IS_NESTED, False):
            header_size += writer.write_u8(
                self._MAGIC_VARINT if use_varints else self._MAGIC_NOVARINT
            )

            header_size += U32Node.size

            context.settings[TDRSettings.IS_NESTED] = True
            is_initial_class = True

        with EndianedBytesIO(endian=writer.endian) as message_writer:
            message_size = 0

            write_context = context.fork(state=value)

            for member in self.members:
                member_value = getattr(value, member.name)
                if member_value is None:
                    continue

                meta = cast(TDRMetadata, member.metadata)

                type_id = self._get_type_id_for_node(member.node)
                if use_varints and type_id.can_be_converted_to_varint():
                    type_id = TDRTLVTypeId.VARINT

                message_size += TDRTLVTag(meta["field_id"], type_id).write_to(
                    message_writer, write_context
                )

                match type_id:
                    case TDRTLVTypeId.VARINT:
                        message_size += message_writer.write_varint(member_value)
                    case _:  # TDRTLVTypeId.LENGTH_DELIMITED is handled by str/bytes with prefixed_length[u32], or this class node
                        message_size += member.node.write_to(
                            member_value, message_writer, write_context
                        )

            size += writer.write_u32(header_size + message_size)
            size += writer.write_bytes(message_writer.getvalue(), False)

        if is_initial_class:
            del context.settings[TDRSettings.IS_NESTED]

        return size


class TDROneofBinarySerializable(
    BinarySerializable[custom_root_node[TDROneofClassNode]]
):
    pass


class TDRBinarySerializable(BinarySerializable[custom_root_node[TDRClassNode]]):
    pass


class TDRTLVBinarySerializable(BinarySerializable[custom_root_node[TDRTLVClassNode]]):
    def write_to(self, writer, context=None, use_varint: bool = False):
        context = context or SerializationContext()

        if TDRSettings.USE_VARINT not in context.settings:
            context.settings[TDRSettings.USE_VARINT] = use_varint

        return super().write_to(writer, context)

    def to_bytes(
        self,
        endian: Literal["<", ">"] = "<",
        context: SerializationContext | None = None,
        use_varint: bool = False,
    ) -> bytes:
        with EndianedBytesIO(endian=endian) as writer:
            self.write_to(writer, context, use_varint)
            return writer.getvalue()


type tdr_bytes = custom[bytes, prefixed_length[u32]]
type tdr_str = custom[str, prefixed_length[u32]]
