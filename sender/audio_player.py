"""在 Windows 的預設音訊裝置播放產生的 WAV。"""

from pathlib import Path


def play_wav(path: Path) -> None:
    # 只有要求播放才載入 Windows 專用模組，其他系統仍可輸出 WAV。
    try:
        import winsound
    except ImportError as exc:
        raise RuntimeError("--play is available on Windows. Open the WAV in an audio player.") from exc

    # 若檔案無法播放，停用系統提示音作為替代，避免誤認為已發送。
    winsound.PlaySound(str(path.resolve()), winsound.SND_FILENAME | winsound.SND_NODEFAULT)
