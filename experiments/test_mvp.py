"""成員 A 的驗收測試，涵蓋加密驗證與 FSK 音檔輸出。"""

import math
import struct
import unittest
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

from common.crypto import (
    AuthenticationError,
    ProtocolError,
    decrypt_text,
    encrypt_text,
    generate_key,
)
from sender.modulator import write_wav


class EncryptionTests(unittest.TestCase):
    def setUp(self):
        self.key = generate_key()

    def test_round_trip(self):
        self.assertEqual(len(self.key), 32)
        for text in ("Hello", "你好，聲波 🎵"):
            with self.subTest(text=text):
                self.assertEqual(decrypt_text(encrypt_text(text, self.key), self.key), text)

    def test_wrong_key_is_rejected(self):
        frame = encrypt_text("Hello", self.key)
        wrong_key = bytes([self.key[0] ^ 1]) + self.key[1:]
        with self.assertRaises(AuthenticationError):
            decrypt_text(frame, wrong_key)

    def test_changed_ciphertext_or_tag_is_rejected(self):
        frame = encrypt_text("Hello", self.key)
        # 末尾 16 個位元組是驗證標籤。分別翻轉密文和標籤各一個位元。
        for offset in (-17, -1):
            with self.subTest(offset=offset):
                changed = bytearray(frame)
                changed[offset] ^= 1
                with self.assertRaises(AuthenticationError):
                    decrypt_text(bytes(changed), self.key)

    def test_truncated_or_extended_frame_is_rejected(self):
        frame = encrypt_text("Hello", self.key)
        # 依序模擬標頭截斷、資料截斷，以及封包尾端多出資料。
        for malformed in (frame[:4], frame[:-1], frame + b"\x00"):
            with self.subTest(length=len(malformed)):
                with self.assertRaises(ProtocolError):
                    decrypt_text(malformed, self.key)

    def test_utf8_byte_length(self):
        # 「界」在 UTF-8 佔 3 個位元組，85 個加上驚嘆號剛好達上限。
        max_text = "界" * 85 + "!"
        self.assertEqual(len(max_text.encode("utf-8")), 256)
        self.assertEqual(decrypt_text(encrypt_text(max_text, self.key), self.key), max_text)
        for text in ("", max_text + "!", "界" * 86):
            with self.subTest(byte_length=len(text.encode("utf-8"))):
                with self.assertRaises(ValueError):
                    encrypt_text(text, self.key)

    def test_nonce_changes_for_each_message(self):
        first = encrypt_text("Hello", self.key)
        second = encrypt_text("Hello", self.key)
        # 跳過 5 個位元組的標頭，比較緊接著的 12 個 nonce 位元組。
        self.assertNotEqual(first[5:17], second[5:17])


class FskWavTests(unittest.TestCase):
    def test_wav_format_and_symbol_sequence(self):
        frame = encrypt_text("Hello", generate_key())
        # 直接依格式規格建立預期位元序列，獨立核對發送器的輸出。
        transmission = b"\x55" * 8 + b"\xd3\x91" + frame
        expected_bits = "".join(f"{byte:08b}" for byte in transmission)
        silence_samples = 4_800
        samples_per_symbol = 960
        expected_samples = 2 * silence_samples + samples_per_symbol * len(expected_bits)

        with TemporaryDirectory() as directory:
            path = Path(directory) / "hello.wav"
            write_wav(frame, path)
            with wave.open(str(path), "rb") as wav:
                self.assertEqual(wav.getnchannels(), 1)
                self.assertEqual(wav.getsampwidth(), 2)
                self.assertEqual(wav.getframerate(), 48_000)
                self.assertEqual(wav.getcomptype(), "NONE")
                self.assertEqual(wav.getnframes(), expected_samples)
                raw_samples = wav.readframes(expected_samples)

        samples = struct.unpack(f"<{expected_samples}h", raw_samples)
        self.assertFalse(any(samples[:silence_samples]))
        self.assertFalse(any(samples[-silence_samples:]))

        # 每段數出由零或負值轉為正值的次數，估算週期數以辨別 0 與 1。
        for index, bit in enumerate(expected_bits):
            start = silence_samples + index * samples_per_symbol
            symbol = samples[start : start + samples_per_symbol]
            crossings = sum(before <= 0 < after for before, after in zip(symbol, symbol[1:]))
            expected_cycles = (1_200, 2_200)[int(bit)] * samples_per_symbol / 48_000
            self.assertTrue(
                math.isclose(crossings, expected_cycles, abs_tol=1),
                f"symbol {index}, bit {bit}: measured {crossings} cycles",
            )


if __name__ == "__main__":
    unittest.main()
