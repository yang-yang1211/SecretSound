"""聲音通道中的 v1 資料框格式。

資料框從固定標記 AS 開始，依序為標頭、nonce、密文及驗證標籤。
前導碼和同步字由 FSK 模組另外加在資料框前面。
"""

from struct import Struct


MAGIC = b"AS"
VERSION = 1
NONCE_SIZE = 12
TAG_SIZE = 16
MAX_TEXT_BYTES = 256

# 標頭共 5 bytes。大端序排列 2-byte 固定標記、1-byte 版本、2-byte 主體長度。
HEADER = Struct(">2sBH")
MIN_BODY_SIZE = NONCE_SIZE + TAG_SIZE + 1
MAX_BODY_SIZE = NONCE_SIZE + TAG_SIZE + MAX_TEXT_BYTES


class ProtocolError(ValueError):
    """文字或收到的資料不符合 v1 資料框規格。"""


def make_header(text_size: int) -> bytes:
    """從 UTF-8 明文的位元組數計算資料框標頭。"""
    if not 1 <= text_size <= MAX_TEXT_BYTES:
        raise ProtocolError(f"Text must occupy 1 to {MAX_TEXT_BYTES} UTF-8 bytes.")

    # AES-GCM 密文與明文等長，主體長度也包含 nonce 和驗證標籤。
    body_size = NONCE_SIZE + text_size + TAG_SIZE
    return HEADER.pack(MAGIC, VERSION, body_size)


def split_frame(frame: bytes) -> tuple[bytes, bytes, bytes]:
    """檢查基本格式，回傳標頭、nonce、以及附有標籤的密文。"""
    if len(frame) < HEADER.size:
        raise ProtocolError("The frame header is incomplete.")

    magic, version, body_size = HEADER.unpack_from(frame)
    if magic != MAGIC or version != VERSION:
        raise ProtocolError("Unsupported frame format.")
    if not MIN_BODY_SIZE <= body_size <= MAX_BODY_SIZE:
        raise ProtocolError("The frame body length is outside the supported range.")
    # 要求恰好一個完整資料框，避免把截斷或多出的資料送入解密。
    if len(frame) != HEADER.size + body_size:
        raise ProtocolError("The frame length does not match its header.")

    nonce_end = HEADER.size + NONCE_SIZE
    return frame[:HEADER.size], frame[HEADER.size:nonce_end], frame[nonce_end:]
