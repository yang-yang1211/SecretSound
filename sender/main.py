"""發送端指令入口。keygen 建立金鑰，send 加密文字並輸出 FSK WAV。"""

import argparse
import getpass
import os
import sys
from pathlib import Path

from common.crypto import KEY_SIZE, encrypt_text, generate_key
from sender.audio_player import play_wav
from sender.modulator import write_wav


def _create_key(path: Path) -> None:
    """建立金鑰檔並保護現有的同名檔案。"""
    def private_opener(filename: str, flags: int) -> int:
        # 支援 POSIX 權限的系統會限制新檔案只有擁有者可讀寫。
        return os.open(filename, flags, 0o600)

    with open(path, "xb", opener=private_opener) as key_file:
        key_file.write(generate_key())


def _read_key(path: Path) -> bytes:
    with path.open("rb") as key_file:
        # 多讀一個位元組就能辨識超長檔案，不必把誤指定的大檔讀完。
        return key_file.read(KEY_SIZE + 1)


def _make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="SecretSound acoustic sender")
    commands = parser.add_subparsers(dest="command", required=True)

    keygen = commands.add_parser("keygen", help="create a pre-shared key file")
    keygen.add_argument("--out", required=True, type=Path, help="new key file")

    send = commands.add_parser("send", help="encrypt text and create an FSK WAV")
    send.add_argument("--key", required=True, type=Path, help="pre-shared key file")
    send.add_argument("--wav", required=True, type=Path, help="new output WAV file")
    send.add_argument("--text", help="test message; omit to enter it interactively")
    send.add_argument("--play", action="store_true", help="play the WAV after saving it (Windows)")
    return parser


def main() -> int:
    """執行使用者選擇的指令，回傳程序的結束狀態。"""
    args = _make_parser().parse_args()
    try:
        if args.command == "keygen":
            _create_key(args.out)
            print(f"Key created: {args.out}")
            return 0

        # 省略 --text 時由終端提示輸入，避免明文留在命令歷史。
        key = _read_key(args.key)
        text = args.text if args.text is not None else getpass.getpass("Message: ")
        # 明文先變成加密資料框，再由 FSK 模組轉成 WAV。
        write_wav(encrypt_text(text, key), args.wav)
        print(f"WAV saved: {args.wav}", flush=True)
        if args.play:
            play_wav(args.wav)
    except (EOFError, KeyboardInterrupt):
        print("Input cancelled.", file=sys.stderr)
        return 1
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
