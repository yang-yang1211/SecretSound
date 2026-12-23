"""用 AES-256-GCM 加密 UTF-8 文字，並驗證收到的資料框。"""

import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .protocol import NONCE_SIZE, ProtocolError, make_header, split_frame


KEY_SIZE = 32  # AES-256 的 256 位元金鑰等於 32 位元組


class AuthenticationError(ValueError):
    """資料在指定金鑰下未通過驗證。"""


def generate_key() -> bytes:
    """產生隨機金鑰，發送端與接收端需事先持有同一份。"""
    return AESGCM.generate_key(bit_length=KEY_SIZE * 8)


def _cipher(key: bytes) -> AESGCM:
    if not isinstance(key, bytes) or len(key) != KEY_SIZE:
        raise ValueError(f"The key must contain exactly {KEY_SIZE} bytes.")
    return AESGCM(key)


def encrypt_text(text: str, key: bytes) -> bytes:
    """將文字加密並組成可交給 FSK 模組的資料框。"""
    try:
        plaintext = text.encode("utf-8")
    except UnicodeEncodeError:
        raise ProtocolError("The supplied text cannot be encoded as UTF-8.") from None

    # 封包長度以編碼後的 UTF-8 位元組計算。
    header = make_header(len(plaintext))
    # 同一把金鑰不得重複使用 nonce，因此每次加密都重新隨機產生。
    nonce = secrets.token_bytes(NONCE_SIZE)
    # 標頭保持可讀，用 AAD 一起驗證。函式庫會把驗證標籤附在密文末端。
    ciphertext = _cipher(key).encrypt(nonce, plaintext, header)
    return header + nonce + ciphertext


def decrypt_text(frame: bytes, key: bytes) -> str:
    """先檢查封包格式，再驗證並還原文字。"""
    header, nonce, ciphertext = split_frame(frame)
    try:
        plaintext = _cipher(key).decrypt(nonce, ciphertext, header)
    except InvalidTag:
        raise AuthenticationError("The encrypted frame failed authentication.") from None

    # 只有通過 AES-GCM 驗證的資料才會進入文字解碼。
    try:
        return plaintext.decode("utf-8")
    except UnicodeDecodeError:
        raise ProtocolError("The authenticated payload is not valid UTF-8.") from None
