from typing import NamedTuple, Self


class Version(NamedTuple):
    major: int = 0
    minor: int = 0
    patch: int = 0
    build: int = 0

    def to_u64(self) -> int:
        return (self.major << 48) | (self.minor << 32) | (self.patch << 16) | self.build

    @classmethod
    def from_u64(cls, value: int) -> Self:
        return cls(
            (value >> 48) & 0xFFFF,
            (value >> 32) & 0xFFFF,
            (value >> 16) & 0xFFFF,
            value & 0xFFFF,
        )

    @classmethod
    def from_str(cls, value: str) -> Self:
        parts = [int(x) for x in value.split(".")]
        if len(parts) != 4:
            raise RuntimeError(f"invalid version: {value}")

        return cls(*parts)
