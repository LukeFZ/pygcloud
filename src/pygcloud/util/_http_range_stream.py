from io import RawIOBase

import niquests

from dataclasses import dataclass
from bier.EndianedBinaryIO import EndianedBufferedReader

from collections.abc import Buffer


@dataclass
class ContentRangeHeader:
    unit: str
    start: int
    end: int

    @classmethod
    def from_string(cls, header: str):
        parts = header.split(" ", 1)

        unit = parts[0]
        content_range, size = parts[1].split("/", 1)
        if content_range == "*" or size == "*":
            raise RuntimeError(f"Invalid Content-Range header: {header}")

        start, end = [int(x) for x in content_range.split("-", 1)]
        return cls(unit, start, end)


class HttpRangeStream(RawIOBase):
    _url: str
    _session: niquests.Session

    _total_file_length: int
    _download_chunk_size: int

    _closed: bool

    def __init__(self, url: str, download_chunk_size: int = 1024 * 1024):
        self._url = url
        self._session = niquests.Session()

        self._total_file_length = self._fetch_remote_file_length()
        self._download_chunk_size = download_chunk_size

        self._closed = False

    @classmethod
    def create_buffered_reader(
        cls, url: str, download_chunk_size: int = 1024 * 1024
    ) -> EndianedBufferedReader:
        return EndianedBufferedReader(
            cls(url, download_chunk_size), download_chunk_size
        )

    def _fetch_remote_file_length(self) -> int:
        head_resp = self._session.head(self._url)
        head_resp.raise_for_status()

        if (
            "accept-ranges" not in head_resp.headers
            or head_resp.headers["accept-ranges"] != "bytes"
        ):
            raise RuntimeError("Server does not support the HTTP Range headers.")

        return int(head_resp.headers["content-length"])

    def _fetch_remote_chunk(self, offset: int, size: int):
        assert offset + size <= self._total_file_length

        chunk_end = offset + size - 1
        # print("Requesting HTTP Range:", f"Range: bytes={offset}-{chunk_end}")

        resp = (
            self._session.get(
                self._url, headers={"Range": f"bytes={offset}-{chunk_end}"}
            )
            .raise_for_status()
            .content
        )
        assert resp is not None

        return resp

    def close(self):
        self._closed = True

    @property
    def closed(self) -> bool:
        return self._closed

    @closed.setter
    def set_closed(self, val: bool):
        self._closed = val

    def readable(self):
        return True

    def seek(self, offset: int, whence: int = 0) -> int:
        match whence:
            case 0:
                self._position = offset
            case 1:
                self._position += offset
            case 2:
                self._position = self._total_file_length - offset

        return self._position

    def seekable(self):
        return True

    def tell(self):
        return self._position

    def read(self, size: int = -1) -> bytes:
        pos = self._position
        end_pos = self._total_file_length if size == -1 else pos + size

        buffer = bytearray(end_pos - pos)
        read_cnt = self.readinto(buffer)
        return bytes(buffer[:read_cnt])

    def readinto(self, buffer: Buffer) -> int | None:
        with memoryview(buffer).cast("B") as view:
            pos = self._position
            end_pos = min(self._total_file_length, pos + len(view))

            remaining_data = end_pos - pos
            already_read = 0

            while remaining_data != 0:
                current_chunk_size = min(remaining_data, self._download_chunk_size)
                chunk = self._fetch_remote_chunk(self._position, current_chunk_size)

                view[already_read : already_read + len(chunk)] = chunk
                self._position += current_chunk_size
                already_read += current_chunk_size
                remaining_data -= current_chunk_size

            return already_read

    # stubbed functions below

    def truncate(self, size: int | None = None) -> int:
        raise NotImplementedError()

    def writable(self) -> bool:
        return False

    def writelines(self, lines) -> None:
        raise NotImplementedError()

    def readall(self) -> bytes:
        raise NotImplementedError()

    def write(self, b) -> int | None:
        raise NotImplementedError()

    def readline(self, size: int | None = -1) -> bytes:
        raise NotImplementedError()

    def readlines(self, hint: int = -1) -> list[bytes]:
        raise NotImplementedError()

    def fileno(self):
        raise OSError()

    def isatty(self):
        return False
