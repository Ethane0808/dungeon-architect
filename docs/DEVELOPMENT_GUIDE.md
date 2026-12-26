# 開發指南

[啟動與操作](../README.md) · [遊戲設計](GAME_DESIGN.md) · [技術規格](TECH_SPEC.md)

## 建立環境

開發環境使用 Python 3.14.7。只玩遊戲時安裝 [requirements.txt](../requirements.txt) 即可。[requirements-dev.txt](../requirements-dev.txt) 另含 pytest。以下指令以 Windows PowerShell 示範，已下載專案時可略過複製步驟。

```powershell
git clone https://github.com/Ethane0808/dungeon-architect.git
cd dungeon-architect
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe main.py
```

Windows 有多個 Python 版本時，可以 `py -3.14 -m venv .venv` 建立環境。macOS 和 Linux 可用 `python3 -m venv .venv`，之後以 `.venv/bin/python` 取代 `.\.venv\Scripts\python.exe`。

## 測試與重播

在專案根目錄執行。下列指令使用獨立的暫存目錄，重跑時請一併執行產生新路徑的第一行。

```powershell
$agentPytestTemp = Join-Path $env:TEMP ('dungeon-architect-agent-' + [guid]::NewGuid().ToString('N'))
.\.venv\Scripts\python.exe -m pytest -ra -W default --basetemp $agentPytestTemp -o "cache_dir=$agentPytestTemp-cache"
.\.venv\Scripts\python.exe -m engine.expedition_demo
.\.venv\Scripts\python.exe -m engine.demo
```

兩個重播都用公開操作，不需開啟遊戲視窗。以下是使用專案預設設定與種子 159 的驗證方式。

| 重播 | 要核對的結果 |
|---|---|
| [一般探險](../data/expedition_demo.json) | 第 22 步到 G4 取寶，取得 9 次行動。第 26 步補回 C4，第 28 步在 A4 獲勝。剩下 3 次行動與 2／5 生命。 |
| [基礎核心規則](../data/mvp_demo.json) | 11 次建造、兩座祭壇啟動，第 22 步進入 G4 獲勝，生命 3／5、補給 5／5。 |

要在視窗內手動核對，可從大廳點 `159` 或執行 `.\.venv\Scripts\python.exe main.py --seed 159`。指定種子只固定初始條件，仍須依序操作。重播檔中的 `card` 從 1 起算，`turns` 是順時針旋轉 90° 的次數，`pos` 是從 0 起算的列與欄。調整平衡值或抽牌順序後，需重新核對兩份重播。

### 按改動選擇測試

| 領域 | 相關檔案（位於 [tests/](../tests/)） |
|---|---|
| 拼接、抽牌、移動 | `test_engine.py`、`test_cards.py`、`test_game.py`、`test_navigation.py` |
| 事件、資源與工具 | `test_events.py`、`test_resources.py`、`test_encounters.py`、`test_tools.py` |
| 關卡、目標及模式 | `test_level.py`、`test_mvp.py`、`test_mvp_demo.py`、`test_expedition.py`、`test_tutorial.py`、`test_endless_difficulty.py` |
| 視窗、介面與持久化 | `test_entrypoints.py`、`test_ui.py`、`test_mvp_ui.py`、`test_expedition_ui.py`、`test_audio.py`、`test_optimizations.py` |

根目錄的 [test_main.py](../test_main.py) 是獨立的 pygame 視窗測試，用來確認顯示驅動。正式入口為 [main.py](../main.py)。

### Windows 測試暫存目錄權限

若 pytest 在 `tmp_path` 建立前出現 WinError 5，或 `.pytest_cache` 寫入出現 WinError 183，先檢查目錄擁有者與 ACL。沙盒代理可能以不同 Windows 帳號執行，卻與桌面帳號共用 TEMP。它建立的私有目錄可能讓桌面帳號無法存取。這是測試環境權限問題，不能只靠遊戲測試在沙盒通過就判定已解決。

僅針對受影響的 pytest 生成目錄恢復父層繼承權限，應由目錄擁有者或經授權的管理員執行。不要更改整個 TEMP、原始碼或虛擬環境的權限，也不要停用警告。之後由桌面帳號執行原本的測試指令，確認沒有錯誤或警告。

沙盒代理後續驗證須為每次執行產生獨立的暫存與 cache 路徑，指令見 [AGENTS.md](../AGENTS.md)，避免再次建立桌面帳號無法使用的預設目錄。

## 修改與審查

1. 從更新後的 `main` 開分支，一個分支處理一項工作。
2. 提交前跑測試。修正抽卡或放置問題時，在 PR 附上 seed 和操作順序，方便組員重現。
3. PR 說明改動與驗證結果，請組員審查後合併。玩法有變動時，同步更新[遊戲設計](GAME_DESIGN.md)與相關測試。
4. 提交程式、測試和共用設定。API 金鑰、本機設定及快取留在本機。

課程要求自行編寫的原始碼中，Python 占比須嚴格大於 50%。計算方式見[技術規格](TECH_SPEC.md#11-課程語言要求)。

## 交付檢查

- 啟動一般探險，確認旋轉、現地施工、遠端規劃、導航、封門、鑿壁和回復包。確認守衛預告、缺口與下一步提示可辨認。
- 取寶前能自由規劃。撤離中選牌、旋轉、預覽與停留不扣行動，最後一步進出口仍可獲勝。確認生命歸零與逾時顯示不同原因，重開後清除撤離狀態。
- 教學須取寶、修補缺口並返回 A4。無盡模式須能在進入核心後換層，確認資源延續、工具次數重設以及跨層紀錄。
- 用 H 翻完四頁手冊、F2 切換語言，檢查字距及截字。確認 F3、F4、F11、視窗失焦與偏好保存。另在桌面實機確認音量、全螢幕縮放和鍵鼠操作。
- 展示資料只保留 [V2E 英文 PDF](../posters/DungeonArchitect_Poster_v2E_FullBleed_EN.pdf)、[同版 PNG](../posters/DungeonArchitect_Poster_v2E_FullBleed_EN.png) 及 [MP4 影片](../videos/DungeonArchitect_Demo_Trailer.mp4)。預覽影格及比較圖留在本機，更新檔名時同步修正首頁連結。
- 在另一台電腦依安裝步驟驗收，核對[字型](../assets/fonts/README.md)與[音訊](../assets/audio/CREDITS.txt)授權檔案。
