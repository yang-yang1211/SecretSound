# SecretSound 發送端 MVP

成員 A 的發送端可將 1–256 個 UTF-8 位元組的短文字轉成加密音訊。可先播放 [7.88 秒的 `Hello` 範例](data/hello.wav)，再自行產生一份音檔。

```text
輸入文字 → AES-256-GCM 加密並組成資料框 → FSK 轉成 WAV → 選擇播放
```

## 快速開始

用 Python 3.9 以上，在專案根目錄開啟終端機並依序執行。

```powershell
python -m pip install -r requirements.txt
python -m sender.main keygen --out demo.key
python -m sender.main send --key demo.key --wav demo.wav --text "Hello"
```

成功後會看到 `Key created: demo.key` 和 `WAV saved: demo.wav`，兩個檔案都在目前目錄。`demo.key` 是 32 位元組的二進位金鑰，發送端與接收端須使用同一份，請透過可信任管道交付。每次輸出金鑰或音檔時都要用新檔名。

- **播放**　用播放器開啟 `demo.wav`。Windows 可在 `send` 指令加上 `--play`，讓程式在儲存後直接播放。
- **互動輸入**　省略 `--text`，看到 `Message:` 時再輸入文字，以免明文留在終端機的指令歷史。

## 程式導覽

| 檔案 | 負責的步驟 |
| --- | --- |
| [`sender/main.py`](sender/main.py) | 命令列入口。`keygen` 建立金鑰，`send` 讀入文字並串起加密、產檔與選用的播放。 |
| [`common/crypto.py`](common/crypto.py) | 文字與 UTF-8 位元組轉換、AES-GCM 加密、解密及完整性驗證。 |
| [`common/protocol.py`](common/protocol.py) | 定義資料框標頭、欄位長度和解析方式。 |
| [`common/config.py`](common/config.py) | 設定取樣率、FSK 頻率、符號時間、前導碼與同步字。 |
| [`sender/modulator.py`](sender/modulator.py) | 把每個位元轉成對應頻率的聲音，寫入 WAV。 |
| [`sender/audio_player.py`](sender/audio_player.py) | 在 Windows 用預設喇叭播放 WAV。 |
| [`experiments/test_mvp.py`](experiments/test_mvp.py) | 驗證加解密、錯誤處理和產出的 WAV。 |

## 成員 B 串接規格

可用 [`data/hello.wav`](data/hello.wav) 驗證解碼。依下列格式取出資料框並通過解密驗證後，應得到 `Hello`。

### 音訊格式

| 項目 | 設定 |
| --- | --- |
| WAV | 48,000 Hz、單聲道、16-bit little-endian PCM |
| FSK | `0` 為 1,200 Hz，`1` 為 2,200 Hz |
| 符號時間 | 每個位元 20 ms，共 960 個樣本，每個位元組以最高位元開始 |
| 傳送順序 | 100 ms 靜音 → 8 個 `0x55` → `D3 91` 同步字 → 資料框 → 100 ms 靜音 |

### 資料框 v1

| 欄位 | 規格 |
| --- | --- |
| 固定標記 | 2 bytes，ASCII `AS` |
| 版本 | 1 byte，`01` |
| 資料長度 | 2 bytes，unsigned big-endian，等於 nonce、密文、tag 的總長度，範圍 29–284 bytes |
| Nonce | 12 bytes，每次加密重新隨機產生 |
| 密文 | 1–256 bytes，與原始 UTF-8 資料等長 |
| 驗證標籤 | 16 bytes，附在密文末端 |

同步字後的前 5 bytes 是資料框標頭，也就是 AES-GCM 的附加驗證資料（AAD）。接收端依標頭的資料長度讀取 nonce、密文和驗證標籤，再把從 `AS` 開始的完整資料框交給 `decrypt_text(frame, key)`。

### 解密範例

```python
from common.crypto import decrypt_text

# 這把公開測試金鑰專用於 data/hello.wav。
test_key = bytes.fromhex("000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f")
text = decrypt_text(frame, test_key)  # frame 是接收端從 WAV 取出的完整資料框。
```

`decrypt_text` 只在驗證成功後回傳文字。資料框格式錯誤會拋出 `ProtocolError`，金鑰長度錯誤會拋出 `ValueError`，使用不同的 32 位元組金鑰或資料驗證失敗會拋出 `AuthenticationError`。[cryptography 的 AES-GCM 文件](https://cryptography.io/en/latest/hazmat/primitives/aead/#cryptography.hazmat.primitives.ciphers.aead.AESGCM)

## 驗收

```powershell
python -m unittest discover -s experiments -v
```

測試涵蓋中英文加解密、拒絕錯誤金鑰與遭竄改的密文或標籤、封包長度及 WAV 的位元順序。實測範圍是檔案與加密模組，喇叭到樹莓派的傳輸距離和抗噪表現留待實體整合。重播防禦屬延伸功能。

## 常見問題

| 情況 | 處理方式 |
| --- | --- |
| `No module named 'cryptography'` | 用執行發送端的同一個 Python 重跑 `python -m pip install -r requirements.txt`。 |
| `FileExistsError` 或檔案已存在 | 保留現有金鑰，用 `--key` 指向它，並在 `--wav` 指定新的音檔名稱。要另產一把金鑰時，為 `--out` 指定新檔名。 |
| 訊息超過大小上限 | 縮短文字。上限是 256 個 UTF-8 位元組，每個中文字通常占 3 個位元組。 |
