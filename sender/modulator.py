"""用兩種頻率代表 0 和 1，將資料框轉成單聲道 FSK WAV。"""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

from common.config import ONE_HZ, PREAMBLE, SAMPLE_RATE, SILENCE_MS, SYMBOL_MS, SYNC_WORD, ZERO_HZ

_SAMPLE_WIDTH = 2  # 每個 16-bit PCM 樣本占 2 bytes
_AMPLITUDE = 12_000  # 峰值留在 16-bit PCM 的可用振幅內


def _tone(frequency: int, sample_count: int) -> bytes:
    """產生一個符號長度的正弦波，再編碼成小端序 PCM。"""
    phase_step = math.tau * frequency / SAMPLE_RATE
    samples = (round(_AMPLITUDE * math.sin(phase_step * index)) for index in range(sample_count))
    return struct.pack(f"<{sample_count}h", *samples)


def write_wav(frame: bytes, path: str | Path) -> None:
    """依序寫入靜音、前導碼、同步字、資料框與尾端靜音。"""
    # WAV 操作的是樣本數。以 48 kHz 計算，每個 20 ms 符號有 960 個樣本。
    samples_per_symbol = SAMPLE_RATE * SYMBOL_MS // 1_000
    silence_samples = SAMPLE_RATE * SILENCE_MS // 1_000
    silence = bytes(silence_samples * _SAMPLE_WIDTH)
    tones = (_tone(ZERO_HZ, samples_per_symbol), _tone(ONE_HZ, samples_per_symbol))
    transmission = PREAMBLE + SYNC_WORD + frame

    with Path(path).open("xb") as handle, wave.open(handle, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(_SAMPLE_WIDTH)
        wav.setframerate(SAMPLE_RATE)
        wav.setnframes(2 * silence_samples + 8 * len(transmission) * samples_per_symbol)
        wav.writeframesraw(silence)
        for byte in transmission:
            # 從最高位元到最低位元，逐一寫入對應頻率的波形。
            for shift in range(7, -1, -1):
                wav.writeframesraw(tones[(byte >> shift) & 1])
        wav.writeframesraw(silence)
