from ._cryptography import decrypt_ifs_block, hash_string
from ._jenkins import hashlittle2
from ..util import HttpRangeStream

from typing import ClassVar, Self
from collections.abc import Callable
from bier.serialization import (
    u16,
    u32,
    u64,
    custom,
    static_length,
    BinarySerializable,
)
from bier.EndianedBinaryIO import (
    EndianedBytesIO,
    EndianedFileIO,
    EndianedIOBase,
)
from dataclasses import dataclass
from enum import IntFlag
from pathlib import Path

import lzma
import bz2
import zlib


@dataclass
class _NIFSHeader(BinarySerializable):
    magic: custom[bytes, static_length[4]]
    header_size: u32
    format_version: u16
    sector_size: u16
    archive_size: u64
    bet_table_pos: u64
    het_table_pos: u64
    md5_table_pos: u64
    bitmap_pos: u64
    het_table_size: u64
    bet_table_size: u64
    md5_table_size: u64
    bitmap_size: u64
    md5_piece_size: u32
    raw_chunk_size: u32
    md5_patch_base_tag: custom[bytes, static_length[16]]
    md5_patched_tag: custom[bytes, static_length[16]]
    md5_bet_table: custom[bytes, static_length[16]]
    md5_het_table: custom[bytes, static_length[16]]
    md5_ifs_header: custom[bytes, static_length[16]]


@dataclass
class _ExtTableHeader(BinarySerializable):
    magic: custom[bytes, static_length[4]]
    version: u32
    data_size: u32


@dataclass
class _HetTableHeader(BinarySerializable):
    table_size: u32
    max_file_count: u32
    hash_table_size: u32
    hash_entry_size: u32
    index_size_total: u32
    index_size_extra: u32
    index_size: u32
    index_table_size: u32


HET_MAGIC: bytes = b"HET\x1a"
BET_MAGIC: bytes = b"BET\x1a"
DEFAULT_HET_KEY: int = 0xC3AF3770
DEFAULT_BET_KEY: int = 0xEC83B3A3


@dataclass
class _BetTableHeader(BinarySerializable):
    table_size: u32
    file_count: u32
    table_entry_size: u32
    bit_index_file_pos: u32
    bit_index_file_size: u32
    bit_index_cmp_size: u32
    bit_index_flag_index: u32
    bit_index_file_md5: u32
    bit_index_unknown: u32
    bit_count_file_pos: u32
    bit_count_file_size: u32
    bit_count_cmp_size: u32
    bit_count_flag_index: u32
    bit_count_file_md5: u32
    bit_count_unknown: u32
    bet_hash_size_total: u32
    bet_hash_size_extra: u32
    bet_hash_size: u32
    bet_hash_array_size: u32
    bit_index_parent_hash: u32
    bit_count_parent_hash: u32


class _BetTableEntryFlags(IntFlag):
    Compressed = 0x200
    Encrypted = 0x10000
    UsePositionSpecificFileKey = 0x20000
    SingleUnit = 0x1000000
    PerformCrcChecks = 0x4000000
    Directory = 0x8000000
    Exists = 0x80000000


@dataclass
class _BetTableEntry:
    pos: int
    size: int
    cmp_size: int
    flag_index: _BetTableEntryFlags
    md5: int
    parent_hash: int
    name_hash: int

    het_index: int


class NIFSArchive:
    NIFS_MAGIC: ClassVar[bytes] = b"nifs"

    _stream: EndianedIOBase
    _file_name: str

    _header: _NIFSHeader
    _bet_entries: list[_BetTableEntry]
    _het_header: _HetTableHeader

    def __init__(self, data: EndianedIOBase, file_name: str = ""):
        self._stream = data
        self._file_name = file_name

        if "password=" in self._file_name:
            raise NotImplementedError("Files with passwords are not supported")

        self._header = self._load_header()
        self._bet_entries = self._load_bet_table()
        self._het_header = self._load_het_table()

    @classmethod
    def from_bytes(cls, data: bytes, file_name: str = "") -> Self:
        return cls(EndianedBytesIO(data), file_name)

    @classmethod
    def from_file(cls, file: str | Path) -> Self:
        return cls(
            EndianedFileIO(file, "rb"), file.name if isinstance(file, Path) else file
        )

    @classmethod
    def from_url(cls, url: str, download_chunk_size: int = 1024 * 1024) -> Self:
        file_name = url.rsplit("/", 1)[1]
        return cls(
            HttpRangeStream.create_buffered_reader(url, download_chunk_size), file_name
        )

    def _read_struct[T: BinarySerializable](self, typ: type[T]) -> T:
        return typ.read_from(self._stream)

    def _read_bits(self, data: bytes, index: int, count: int) -> int:
        byt_offset = index // 8

        value = 0
        current_bit = 1
        for _ in range(count):
            byt_offset = index // 8
            bit_offset = index % 8

            if ((data[byt_offset] >> bit_offset) & 1) == 1:
                value |= current_bit

            current_bit <<= 1
            index += 1

        return value

    def _load_header(self) -> _NIFSHeader:
        self._stream.seek(0, 0)
        header = self._read_struct(_NIFSHeader)
        if header.magic != self.NIFS_MAGIC:
            raise RuntimeError(f"Invalid NIFS magic: {header.magic.hex()}")

        return header

    def _load_ext_table(
        self,
        pos: int,
        size: int,
        magic: bytes,
        key: int,
    ) -> bytes:
        self._stream.seek(pos, 0)
        ext_header = self._read_struct(_ExtTableHeader)
        if ext_header.magic != magic:
            raise RuntimeError(
                f"Ext table magic mismatch: {ext_header.magic.hex()} vs. {magic.hex()}"
            )

        if ext_header.data_size + 12 != size:
            raise NotImplementedError("Compressed ext tables not supported")

        encrypted_table = self._stream.read(size - 12)
        return decrypt_ifs_block(encrypted_table, key)

    def _load_bet_table(self) -> list[_BetTableEntry]:
        bet_table = self._load_ext_table(
            self._header.bet_table_pos,
            self._header.bet_table_size,
            BET_MAGIC,
            DEFAULT_BET_KEY,
        )

        with EndianedBytesIO(bet_table) as reader:
            header = _BetTableHeader.read_from(reader)
            bet_table_entries = reader.read(
                ((header.table_entry_size * header.file_count) + 7) // 8
            )

            bet_table_hashes = reader.read(
                ((header.bet_hash_size_total * header.file_count) + 7) // 8
            )

            file_table: list[_BetTableEntry] = []

            current_entry_offset = 0
            current_hash_offset = 0
            for _ in range(header.file_count):
                file_position = self._read_bits(
                    bet_table_entries,
                    current_entry_offset + header.bit_index_file_pos,
                    header.bit_count_file_pos,
                )
                file_size = self._read_bits(
                    bet_table_entries,
                    current_entry_offset + header.bit_index_file_size,
                    header.bit_count_file_size,
                )
                cmp_size = self._read_bits(
                    bet_table_entries,
                    current_entry_offset + header.bit_index_cmp_size,
                    header.bit_count_cmp_size,
                )
                flag_index = self._read_bits(
                    bet_table_entries,
                    current_entry_offset + header.bit_index_flag_index,
                    header.bit_count_flag_index,
                )
                file_md5 = self._read_bits(
                    bet_table_entries,
                    current_entry_offset + header.bit_index_file_md5,
                    header.bit_count_file_md5,
                )
                parent_hash = self._read_bits(
                    bet_table_entries,
                    current_entry_offset + header.bit_index_parent_hash,
                    header.bit_count_parent_hash,
                )

                name_hash = self._read_bits(
                    bet_table_hashes, current_hash_offset, header.bet_hash_size
                )

                file_table.append(
                    _BetTableEntry(
                        file_position,
                        file_size,
                        cmp_size,
                        _BetTableEntryFlags(flag_index),
                        file_md5,
                        parent_hash,
                        name_hash,
                        0,
                    )
                )

                current_hash_offset += header.bet_hash_size_total
                current_entry_offset += header.table_entry_size

            return file_table

    def _load_het_table(self) -> _HetTableHeader:
        het_table = self._load_ext_table(
            self._header.het_table_pos,
            self._header.het_table_size,
            HET_MAGIC,
            DEFAULT_HET_KEY,
        )

        with EndianedBytesIO(het_table) as reader:
            header = _HetTableHeader.read_from(reader)
            het_hash_table = reader.read(header.hash_table_size)
            het_index_table = reader.read(header.index_table_size)

            for idx in range(header.hash_table_size):
                hash_idx = het_hash_table[idx]
                if hash_idx != 0:
                    current_idx = self._read_bits(
                        het_index_table,
                        idx * header.index_size_total,
                        header.index_size,
                    )

                    self._bet_entries[current_idx].name_hash += hash_idx << 56
                    self._bet_entries[current_idx].het_index = idx

            return header

    def _hash_file_name(self, file_name: str) -> int:
        hashed_name = file_name.lower()
        secondary, primary = hashlittle2(hashed_name.encode("utf-8"), 2, 1)
        return secondary | (primary << 32)

    def _lookup_entry_by_name(self, name: str) -> _BetTableEntry:
        name = name.replace("/", "\\")
        name_hash = self._hash_file_name(name)

        and_mask = (1 << self._het_header.hash_entry_size) - 1
        or_mask = 1 << (self._het_header.hash_entry_size - 1)

        file_name_hash = or_mask | (name_hash & and_mask)

        # used for table lookups, we just iterate through all
        # het_hash = file_name_hash >> (self._het_header.hash_entry_size - 8)
        # bet_hash = file_name_hash & (and_mask >> 8)

        for entry in self._bet_entries:
            if entry.name_hash == file_name_hash:
                return entry

        raise RuntimeError(f"Failed to find entry for {name}")

    def _decrypt_file_key(self, entry: _BetTableEntry, file_name: str | None):
        plain_file_name = file_name or f".File{entry.name_hash}."
        file_key = hash_string(plain_file_name, 0x300)
        if entry.flag_index & _BetTableEntryFlags.UsePositionSpecificFileKey:
            return (entry.size ^ (entry.pos + file_key)) & 0xFFFFFFFF

        return file_key

    def _decompress_buffer(self, buffer: bytes) -> bytes:
        compression_type, current_buffer = buffer[0], buffer[1:]

        if compression_type == 0x20:
            return lzma.decompress(buffer[1:])

        if compression_type & 0x10 == 0x10:
            current_buffer = bz2.decompress(current_buffer)

        if compression_type & 0x2 == 0x2:
            current_buffer = zlib.decompress(current_buffer)

        return current_buffer

    def _read_entry(
        self,
        entry: _BetTableEntry,
        file_name: str | None,
        on_sector_read: Callable[[int], None] = lambda _: None,
    ) -> bytes:
        if entry.size == 0:
            return b""

        self._stream.seek(entry.pos)
        decrypt_file_key = self._decrypt_file_key(entry, file_name)

        sector_size = 0x200 << self._header.sector_size

        if entry.flag_index & _BetTableEntryFlags.SingleUnit or (
            (entry.flag_index.value & 0xFF00) == 0
        ):
            data = self._stream.read(entry.cmp_size)
            if entry.flag_index & _BetTableEntryFlags.Encrypted:
                data = decrypt_ifs_block(data, decrypt_file_key)

            if entry.flag_index & _BetTableEntryFlags.Compressed:
                data = self._decompress_buffer(data)

            return data

        # sector_mask = ~(self._header.sector_size - 1)
        sector_count = ((entry.size - 1) // sector_size) + 1

        sector_read_count = sector_count + 1
        if entry.flag_index & _BetTableEntryFlags.PerformCrcChecks:
            sector_read_count += 1

        sector_offsets_buffer = self._stream.read(sector_read_count * 4)
        if entry.flag_index & _BetTableEntryFlags.Encrypted:
            sector_offsets_buffer = decrypt_ifs_block(
                sector_offsets_buffer, decrypt_file_key - 1
            )

        sector_offsets = EndianedBytesIO(sector_offsets_buffer).read_u32_le_array(
            sector_read_count
        )
        file_data = bytearray(entry.size)

        self._stream.seek(entry.pos + sector_offsets[0])
        for i in range(sector_count):
            current_sector_size = sector_offsets[i + 1] - sector_offsets[i]

            target_sector_size = min(len(file_data) - i * sector_size, sector_size)

            sector_data = self._stream.read(current_sector_size)
            if entry.flag_index & _BetTableEntryFlags.Encrypted:
                sector_data = decrypt_ifs_block(sector_data, decrypt_file_key + i)

            if (
                entry.flag_index & _BetTableEntryFlags.Compressed
                and len(sector_data) != target_sector_size
            ):
                sector_data = self._decompress_buffer(sector_data)

            file_data[i * sector_size : (i + 1) * sector_size] = sector_data

            if on_sector_read is not None:
                on_sector_read(target_sector_size)

        return bytes(file_data)

    def is_directory(self, file_name: str) -> bool:
        return (
            self._lookup_entry_by_name(file_name).flag_index
            & _BetTableEntryFlags.Directory
        ) != 0

    def read_file(
        self,
        file_name: str,
        on_sector_read: Callable[[int], None] = lambda _: None,
    ) -> bytes:
        return self._read_entry(
            self._lookup_entry_by_name(file_name), file_name, on_sector_read
        )
