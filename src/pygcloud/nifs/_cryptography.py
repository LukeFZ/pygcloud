def _initialize_ifs_cryptography() -> list[int]:
    table = [0] * 0x500

    seed = 0x100001
    for index1 in range(0x100):
        current_index = index1
        for _ in range(0x5):
            seed = (125 * seed + 3) % 0x2AAAAB
            entry_upper = (seed & 0xFFFF) << 16

            seed = (125 * seed + 3) % 0x2AAAAB
            entry_lower = seed & 0xFFFF

            table[current_index] = entry_upper | entry_lower
            current_index += 0x100

    return table


_IFS_CRYPTO_TABLE = _initialize_ifs_cryptography()


def decrypt_ifs_block(data: bytes, seed: int) -> bytes:
    temp = 0xEEEEEEEE
    data = data  # + b"\x00"
    decrypted = bytearray(data)

    aligned_len = len(data)
    aligned_len &= ~0x3

    for idx in range(0, aligned_len, 4):
        enc_value = int.from_bytes(data[idx : idx + 4], "little")
        tmp2 = (_IFS_CRYPTO_TABLE[(seed & 0xFF) + 0x400] + temp) & 0xFFFFFFFF

        dec_value = ((tmp2 + seed) ^ enc_value) & 0xFFFFFFFF
        decrypted[idx : idx + 4] = dec_value.to_bytes(4, "little")

        seed = ((seed >> 11) | ((~seed << 21) + 0x11111111)) & 0xFFFFFFFF
        temp = (tmp2 + dec_value + (tmp2 << 5) + 3) & 0xFFFFFFFF

    return bytes(decrypted)


def hash_string(value: str, offset: int) -> int:
    hash = 0x7FED7FED
    seed = 0xEEEEEEEE

    value_bytes = value.upper().encode("utf-8")
    for x in value_bytes:
        hash = _IFS_CRYPTO_TABLE[offset + x] ^ (hash + seed)
        hash &= 0xFFFFFFFF
        seed += hash + (seed << 5) + x + 3
        seed &= 0xFFFFFFFF

    return hash
