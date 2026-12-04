from bier.serialization.builtins import u32
from bier.serialization import i32, i16
from dataclasses import dataclass

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Annotated as custom
else:
    from bier.serialization import custom

from ..tdr import TDRTLVBinarySerializable, tdr_str, TDRMetadata


@dataclass(frozen=True)
class TreeNodeEntry(TDRTLVBinarySerializable):
    node_type: custom[i16, TDRMetadata(field_id=1)]
    node_data: custom[TreeNodeData, TDRMetadata(field_id=2, selector_name="node_type")]


@dataclass(frozen=True)
class TreeNodeData(TDRTLVBinarySerializable):
    category: custom[CategoryEntry | None, TDRMetadata(field_id=0)] = None
    leaf: custom[LeafEntry | None, TDRMetadata(field_id=1)] = None


@dataclass(slots=True)
class CategoryEntry(TDRTLVBinarySerializable):
    tree_id: custom[i32, TDRMetadata(field_id=1)]
    category_id: custom[i32, TDRMetadata(field_id=2)]
    parent_id: custom[i32, TDRMetadata(field_id=3)]
    name: custom[tdr_str, TDRMetadata(field_id=4)]
    tag: custom[i32, TDRMetadata(field_id=5)]
    app_attr: custom[AppCustomData, TDRMetadata(field_id=6)]


@dataclass(slots=True)
class AppCustomData(TDRTLVBinarySerializable):
    attr_1: custom[i32, TDRMetadata(field_id=1)]
    attr_2: custom[i32, TDRMetadata(field_id=2)]
    buf: custom[tdr_str, TDRMetadata(field_id=3)]


@dataclass(slots=True)
class LeafEntry(TDRTLVBinarySerializable):
    tree_id: custom[i32, TDRMetadata(field_id=1)]
    leaf_id: custom[i32, TDRMetadata(field_id=2)]
    parent_id: custom[i32, TDRMetadata(field_id=3)]
    flag: custom[u32, TDRMetadata(field_id=4)]
    name: custom[tdr_str, TDRMetadata(field_id=5)]
    tag: custom[i32, TDRMetadata(field_id=6)]
    app_attr: custom[AppCustomData, TDRMetadata(field_id=7)]
    connect_url: custom[tdr_str, TDRMetadata(field_id=8)]
