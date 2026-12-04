from typing import TypedDict, NotRequired, cast
from enum import Enum
from dataclasses import dataclass

from bier.serialization import (
    BinarySerializable,
    SerializationContext,
    ClassNode,
    custom_root_node,
    TypeNode,
    u8,
)
from bier.EndianedBinaryIO import (
    EndianedReaderIOBase,
    EndianedWriterIOBase,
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
    StringNode,
    BytesNode,
    ListNode,
    F64Node,
    EnumNode,
)


# TODO: bier needs to get support for dictionary nodes, then this can be removed
class DictionaryNode[TKey, TValue](TypeNode[dict[TKey, TValue]]):
    key: TypeNode[TKey]
    value: TypeNode[TValue]


# pebble is essentially apache thrift but they widened the sequence ids in the message header to 64 bit (:face_with_raised_eyebrow:)
# there is an existing generator for this but I felt like it would be easy to just implement my own serializer consistent with the others in this library
# (apart from protobuf)

# spec taken from:
# https://github.com/apache/thrift/blob/f62e1b4bf168be8bbe0ec0fcf45bb3f9f7d5eb72/doc/specs/thrift-binary-protocol.md
# https://github.com/apache/thrift/blob/f62e1b4bf168be8bbe0ec0fcf45bb3f9f7d5eb72/doc/specs/thrift-protocol-spec.md
# https://github.com/apache/thrift/blob/f62e1b4bf168be8bbe0ec0fcf45bb3f9f7d5eb72/doc/specs/thrift-rpc.md


class FieldType(u8, Enum):
    STOP = 0
    VOID = 1
    BOOL = 2
    I8 = 3
    DOUBLE = 4
    I16 = 6
    I32 = 8
    I64 = 10
    BINARY = 11
    STRUCT = 12
    MAP = 13
    SET = 14
    LIST = 15


class PebbleMetadata(TypedDict):
    field_id: int
    is_set: NotRequired[bool]


@dataclass(frozen=True)
class PebbleNode[T](ClassNode[T]):
    @staticmethod
    def _read_field_type(reader: EndianedReaderIOBase) -> FieldType:
        return FieldType(reader.read_u8())

    @classmethod
    def _read_field_header(cls, reader: EndianedReaderIOBase) -> tuple[FieldType, int]:
        field_type = cls._read_field_type(reader)
        if field_type == FieldType.STOP:
            return field_type, 0

        field_id = reader.read_i16()
        return field_type, field_id

    @classmethod
    def _get_type_for_node(cls, node: TypeNode) -> FieldType:
        match node:
            case U8Node() | I8Node():
                return FieldType.I8
            case U16Node() | I16Node():
                return FieldType.I16
            case U32Node() | I32Node():
                return FieldType.I32
            case U64Node() | I64Node():
                return FieldType.I64
            case F64Node():
                return FieldType.DOUBLE
            case BytesNode() | StringNode():
                return FieldType.BINARY
            case StructNode():
                return FieldType.STRUCT
            case DictionaryNode():
                return FieldType.MAP
            case ListNode():
                return FieldType.LIST
            case EnumNode():
                return cls._get_type_for_node(node.value_node)
            case _:
                assert False, node

    @classmethod
    def _read_field_value(
        cls,
        reader: EndianedReaderIOBase,
        context: SerializationContext,
        field_type: FieldType,
        field_node: TypeNode,
    ):
        match field_type:
            case FieldType.BOOL:
                return reader.read_bool()
            case FieldType.I8:
                return reader.read_i8()
            case FieldType.DOUBLE:
                return reader.read_f64()
            case FieldType.I16:
                return reader.read_i16()
            case FieldType.I32:
                return reader.read_i32()
            case FieldType.I64:
                return reader.read_i64()
            case FieldType.BINARY:
                data = reader.read_bytes(reader.read_i32())
                if isinstance(field_node, StringNode):
                    data = data.decode("utf-8")

                return data
            case FieldType.STRUCT:
                assert isinstance(field_node, StructNode), type(field_node)
                return field_node.read_from(reader, context)
            case FieldType.MAP:
                assert isinstance(field_node, DictionaryNode), type(field_node)
                key_type = cls._read_field_type(reader)
                value_type = cls._read_field_type(reader)
                size = reader.read_i32()
                return {
                    cls._read_field_value(
                        reader, context, key_type, field_node.key
                    ): cls._read_field_value(
                        reader, context, value_type, field_node.value
                    )
                    for _ in range(size)
                }
            case FieldType.LIST | FieldType.SET:
                assert isinstance(field_node, ListNode), type(field_node)

                element_type = cls._read_field_type(reader)
                size = reader.read_i32()
                return [
                    cls._read_field_value(
                        reader, context, element_type, field_node.elem_node
                    )
                    for _ in range(size)
                ]
            case _:
                assert False, field_type

    def read_from(
        self, reader: EndianedReaderIOBase, context: SerializationContext
    ) -> T:
        members = {
            cast(PebbleMetadata, x.metadata)["field_id"]: x for x in self.members
        }

        read_context = context.fork(state={})

        while True:
            field_type, field_id = self._read_field_header(reader)
            if field_type == FieldType.STOP:
                break

            member = members[field_id]
            member_type = self._get_type_for_node(member.node)
            if cast(PebbleMetadata, member.metadata).get("is_set", False):
                assert member_type == FieldType.LIST, member_type
                member_type = FieldType.SET

            assert member_type == field_type, (
                f"field type mismatch: {field_type} vs. {self._get_type_for_node(member.node)}"
            )

            field_value = self._read_field_value(
                reader, read_context, field_type, member.node
            )
            if isinstance(member.node, EnumNode):
                field_value = member.node.clz(field_value)

            read_context.state[member.name] = field_value

        for member in members.values():
            if member.name not in read_context.state:
                read_context.state[member.name] = None

        return self.call(read_context.state)

    @staticmethod
    def _write_field_type(writer: EndianedWriterIOBase, value: FieldType) -> int:
        return writer.write_u8(value.value)

    @classmethod
    def _write_field_header(
        cls, writer: EndianedWriterIOBase, field_type: FieldType, field_id: int | None
    ) -> int:
        size = 0

        size += cls._write_field_type(writer, field_type)
        if field_id is not None:
            size += writer.write_i16(field_id)

        return size

    @classmethod
    def _write_field_value(
        cls,
        writer: EndianedWriterIOBase,
        context: SerializationContext,
        field_type: FieldType,
        field_node: TypeNode,
        field_value,
    ) -> int:
        match field_type:
            case FieldType.BOOL:
                return writer.write_bool(field_value)
            case FieldType.I8:
                return writer.write_i8(field_value)
            case FieldType.DOUBLE:
                return writer.write_f64(field_value)
            case FieldType.I16:
                return writer.write_i16(field_value)
            case FieldType.I32:
                return writer.write_i32(field_value)
            case FieldType.I64:
                return writer.write_i64(field_value)
            case FieldType.BINARY:
                if isinstance(field_node, StringNode):
                    field_value = field_value.encode("utf-8")

                size = 0
                size += writer.write_i32(len(field_value))
                size += writer.write_bytes(field_value, write_count=False)
                return size
            case FieldType.STRUCT:
                assert isinstance(field_node, StructNode), type(field_node)
                return field_node.write_to(field_value, writer, context)
            case FieldType.MAP:
                assert isinstance(field_node, DictionaryNode), type(field_node)
                key_type = cls._get_type_for_node(field_node.key)
                value_type = cls._get_type_for_node(field_node.value)

                size = 0
                size += cls._write_field_type(writer, key_type)
                size += cls._write_field_type(writer, value_type)
                size += writer.write_i32(len(field_value))
                for key, value in field_value.items():
                    size += cls._write_field_value(
                        writer, context, key_type, field_node.key, key
                    )
                    size += cls._write_field_value(
                        writer, context, value_type, field_node.value, value
                    )

                return size
            case FieldType.LIST | FieldType.SET:
                assert isinstance(field_node, ListNode), type(field_node)

                element_type = cls._get_type_for_node(field_node.elem_node)

                size = 0
                size += cls._write_field_type(writer, element_type)
                size += writer.write_i32(len(field_value))

                for x in field_value:
                    size += cls._write_field_value(
                        writer, context, element_type, field_node.elem_node, x
                    )

                return size
            case _:
                assert False, (field_type, field_value)

    def write_to(
        self, value: T, writer: EndianedWriterIOBase, context: SerializationContext
    ) -> int:
        members = {
            cast(PebbleMetadata, x.metadata)["field_id"]: x for x in self.members
        }

        write_context = context.fork(state=value)
        size = 0

        for field_id, member in members.items():
            if (field_value := getattr(value, member.name)) is None:
                continue

            if isinstance(member.node, EnumNode):
                field_value = field_value.value

            field_type = self._get_type_for_node(member.node)

            size += self._write_field_header(writer, field_type, field_id)
            size += self._write_field_value(
                writer, write_context, field_type, member.node, field_value
            )

        size += self._write_field_header(writer, FieldType.STOP, None)

        return size


class PebbleSerializable(BinarySerializable[custom_root_node[PebbleNode]]):
    pass
