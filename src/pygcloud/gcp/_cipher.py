from Crypto.Cipher import AES

from typing import ClassVar
from abc import ABC, abstractmethod


class Cipher(ABC):
    @abstractmethod
    def __init__(self, key: bytes): ...

    @abstractmethod
    def encrypt(self, data: bytes) -> bytes: ...

    @abstractmethod
    def decrypt(self, data: bytes) -> bytes: ...


class AESCipher(Cipher):
    IV: ClassVar[bytes] = bytes([i for i in range(16)])

    def __init__(self, key: bytes):
        self._key = key

    def encrypt(self, data: bytes) -> bytes:
        data_len = len(data)
        padding_length = 16
        if (data_len & 0xF) > 0xA:
            padding_length += 16

        padding_size = padding_length - (data_len & 0xF)
        data_blob = (
            data + bytes(padding_size - 5 - 1) + b"tsf4g" + bytes([padding_size])
        )

        return AES.new(self._key, AES.MODE_CBC, iv=self.IV).encrypt(data_blob)

    def decrypt(self, data: bytes) -> bytes:
        dec_data = AES.new(self._key, AES.MODE_CBC, iv=self.IV).decrypt(data)
        assert dec_data[-6:-1] == b"tsf4g", f"invalid aes magic {dec_data[-6:-1].hex()}"
        padding_length = dec_data[-1]
        unpadded_length = len(dec_data) - padding_length

        padding_block_size = 16
        if (unpadded_length & 0xF) > 0xA:
            padding_block_size += 16

        assert (padding_block_size - (unpadded_length & 0xF)) == padding_length, (
            "invalid padding"
        )
        return dec_data[:unpadded_length]
