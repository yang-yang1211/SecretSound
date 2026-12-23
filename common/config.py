"""發送與接收必須一致的 FSK 音訊參數。"""

SAMPLE_RATE = 48_000  # 每秒取樣數
SYMBOL_MS = 20  # 每個位元播放 20 ms
ZERO_HZ = 1_200  # 位元 0 的頻率
ONE_HZ = 2_200  # 位元 1 的頻率
SILENCE_MS = 100  # 音訊前後各留 100 ms 靜音
PREAMBLE = b"\x55" * 8  # 交替的 0 和 1，供接收端找符號節奏
SYNC_WORD = b"\xd3\x91"  # 同步字，後面緊接資料框標頭
