# 技術規格

## 1. 技術範圍

[main.py](../main.py) 解析 `--seed` 與 `--fullscreen`，建立 `ExpeditionSession`、初始化 pygame-ce、讀入偏好與紀錄，最後顯示大廳。省略種子時由程式隨機選取。遊戲規則和重播可以獨立於視窗執行。玩家操作請見[首頁](../README.md)，遊戲數值與模式見[遊戲設計](GAME_DESIGN.md)。

### 1.1 課程語言要求

Python 須占全部自行編寫原始碼 **嚴格大於 50%**。若教師未指定算法，以非空白、非純註解的原始碼行數計算。計入主程式、UI、工具與測試，排除依賴、快取、生成碼、編譯成果、素材、資料、文件與 lockfile。重大整合與交付前核對比例，課程指定算法優先。

## 2. 模組與資料流

| 路徑 | 職責 |
|---|---|
| `main.py`、`test_main.py` | 正式遊戲入口與獨立視窗測試。兩者在匯入時都不初始化 pygame。 |
| `engine/directions.py`、`engine/models.py` | 方位、旋轉、`Tile`、棋盤與通行狀態。 |
| `engine/placement.py` | BFS 可達性、候選空格與嚴格拼接。 |
| `engine/navigation.py` | 純 Python 的施工入口判定、穩定 BFS 與最近入口路由，不依賴 pygame。 |
| `engine/cards.py` | 設定驗證、合法放置枚舉、加權抽卡及隱藏事件抽選。 |
| `engine/game.py` | `BuildSession` 管理基礎建造、移動、牌組、寶箱與進房事件。 |
| `engine/mvp.py` | `MvpSession(BuildSession)` 加入現地施工、祭壇、核心、地形、守衛、迴路、道具及遭遇選擇。無盡模式每層使用此類別。 |
| `engine/level.py` | 不可變關卡設定、固定房門向與潛在連通驗證。 |
| `engine/tools.py` | 三種工具的費用和次數，以及封門與鑿壁的幾何驗證。 |
| `engine/demo.py`、[核心重播](../data/mvp_demo.json) | 驗證基礎關卡的核心勝利條件。 |
| `engine/expedition.py` | `ExpeditionSession(MvpSession)` 在核心取寶，管理崩塌、回程、修補缺口與行動上限。 |
| `engine/expedition_demo.py`、[撤離重播](../data/expedition_demo.json) | 以公開操作重播取寶並撤離的完整流程。 |
| `engine/tutorial.py` | `TutorialSession(ExpeditionSession)` 使用固定的房型、事件、座標及五步教學，沿用撤離規則。 |
| `engine/endless.py` | `EndlessRun` 建立樓層、套用難度與資源，管理本局已完成層數。 |
| `engine/encounters.py`、`engine/records.py` | 特殊事件文字與格擋時間窗、個人紀錄及檔案讀寫。 |
| `engine/messages.py`、`ui/locales.py` | `Message` 保留模板與插值，顯示時依語言翻譯。 |
| `ui/app.py`、`ui/screens.py` | `GameApp` 處理輸入、模式、導航與計時。`GameRenderer` 繪製棋盤、大廳、手冊、卡牌和事件面板。 |
| `ui/scene_art.py`、`ui/lobby_art.py`、`ui/event_art.py` | 場景、光影、傳送門、旅人、寶箱與房間事件。 |
| `ui/treasure_art.py`、`ui/collapse_art.py`、`ui/end_animation.py` | 寶庫與攜寶效果、撤離引導與崩塌、終局演出。 |
| `ui/typography.py`、`ui/audio.py` | 英文文字縮放與快取、背景音樂與事件音效。 |
| `engine/events.py` | 讀取類別效果、純函式結算，以及帶實際資源變化的事件通知。 |
| `engine/resources.py` | 不可變的 HP／Supplies 快照、範圍驗證與整數增減。 |
| [基礎設定](../data/prototype_config.json) | 地圖、房型、抽牌、事件、地形、資源、目標、守衛與工具。 |
| [無盡難度](../data/endless_difficulty.json) | 樓層門檻、地形變體、工具次數及事件修正。 |

## 3. 座標與方向

棋盤使用 `board[row][col]`，row、col 為 0–6。UI 顯示欄 A–G、列 1–7，棋盤點擊區域排除右側和下側的外邊界。門牆用布林 tuple 按 N、E、S、W 表示，順時針旋轉 90° 為 `(old[3], old[0], old[1], old[2])`。

## 4. 資料與通行

`Board` 是 7×7 的 `Tile | None` 格陣，`None` 表示空格。主程式載入 `LevelConfig` 的固定房間：預設起點 `(3, 0)` 向北／東／南，祭壇 `(0, 6)` 向南／西、`(6, 6)` 向北／西，核心 `(3, 6)` 向北／南／西。特殊房間的鎖定狀態會影響 BFS 通行，門牆仍照常參與放置驗證。棋盤形狀錯誤會拋出 `ValueError`。`BuildSession` 也能單獨建立只有起點的測試棋盤。

## 5. 規則與狀態更新

### 5.1 可達性與放置

| 介面 | 行為 |
|---|---|
| `reachable_rooms(board, start, locked_specials=())` | BFS 只沿相通且可通行的門走訪。起點越界、為空或上鎖時回傳空集合。 |
| `frontier_cells(board, reachable)` | 找出可達房間的門所朝向的地圖內空格，略過越界來源。 |
| `can_place(tile, pos, board, reachable)` | 依序檢查邊界、空格、朝外的門、至少一個可達入口、全部已建鄰邊，回傳 `(ok, reason)`。 |

### 5.2 抽卡

`enumerate_legal_placements` 對所有候選空格、房型與去重後的旋轉驗證，回傳依位置、房型、旋轉排序的合法選項。旋轉以相對房型基準方向的順時針四分之一圈表示。

`draw_cards(board, start, *, rng, config=None, locked_specials=())` 使用呼叫端提供的 `random.Random`。有合法放置時回傳 `ready`，包含三張卡、整張地圖的合法放置快照與可用卡索引。第一個名額從合法房型抽取，其餘名額提高尚未出現的不同合法幾何形狀的權重。抽出類別後洗牌。無合法放置時回傳 `blocked` 和空資料，保留 RNG 狀態。

`load_card_config` 驗證 7×7、三張卡與強制保底。權重須有限且非負，房型池與各事件池各有正權重，多樣性倍率須至少為 1。合法池權重全為零時，保底名額從該池均勻抽取。

### 5.3 建造與重開

`BuildSession.preview` 和 `legal_cells` 只讀狀態。選卡和旋轉只更新預覽狀態，保留棋盤、手牌、回合與亂數。 `place` 以目前棋盤重新驗證，在暫存資料準備新房間、自動進入事件及下一手，成功才一次更新棋盤、角色、手牌、回合、資源及事件通知。若事件準備失敗則不提交。若抽下一手失敗則另還原亂數狀態。 `restart` 以原 seed 與初始資源快照重建整局。

`BuildSession` 保留原沙盒的全圖建造語義。`MvpSession.geometry_preview`／`planning_cells` 驗證全圖幾何與既有守衛施工路線，供青色規劃格使用。`preview`／`legal_cells` 再要求 `is_local_build_source`，玩家必須位於相鄰且門對門的入口。封門版本以封門後的 doors 做相同分層驗證。`place` 與 `place_with_seal` 會在目前局面與候選副本上重新驗證現地條件。遠端施工失敗不改變棋盤、玩家、資源、工具、手牌、回合或 RNG。

`build_entries` 只接受可通行、在玩家可達集合且與新房門對門的既有房。`shortest_path` 透過 `connected_neighbors` 依 N/E/S/W 做 BFS，路徑含起點與入口、不含未建造目標。`route_to_build_site` 依 `(步數, entry_row, entry_col)` 選入口。UI 的不可變 `BuildPlan` 保存目標、入口、路徑、卡片索引、旋轉與封門方向。任何相關選擇改變都取消計畫。

### 5.4 移動與首次進房事件

`movement_preview(pos)` 回傳 `(ok, reason)`，確認目標相鄰、在地圖內、兩側有門且可通行，不改狀態。`move(pos)` 再驗證並移動一格。只在首次進入普通事件房時更新該房間的 `event_resolved`、`event_outcome`、資源與 `current_event`。起點、祭壇與核心不套用普通事件。一般步行不增加建造數。重建提示與重新開通出路可能調整手牌。

pygame 自動導航每 250ms 最多取 `BuildPlan.path` 的下一格，並呼叫正常的 `MvpSession.move()`，不直接寫入玩家位置。下一格是 `guard_pos`／`guard_next` 時先停。成功一步後若 HP、事件、祭壇或終局改變也停。到入口只顯示確認提示，Enter 才呼叫正式建造。Esc、重開、大廳與終局會清除計畫。手動移動與道具操作會停止自動行走。

`place` 施工後自動進房，與 `move` 共用 `_prepare_entry`，避免放置與進房各發一次獎勵。`Tile.event_outcome` 記錄套用上下限後的實際 `hp`／`supplies` 變化。已滿而增加 0 也會標記結算。`current_event` 保留最近一次事件通知，重開時清除。重訪已結算的普通房間不會重複觸發房間事件，但若遇到守衛攻擊，仍會更新通知。

`EventConfig.from_mapping(data)` 讀取 `events.categories` 與 `events.outcomes`。每類事件可設基本效果與一組 `variants`，各項可指定 `message`、整數 `hp_delta`、`supplies_delta` 與非負整數 `trapped_cache`。`resolve_event(category, pos, resources, config, seed)` 以局種子、座標與類別建立獨立亂數來源，按各項的正整數 `weight`（預設 1）從基本效果與各變體中選取一項，並回傳資源快照與通知。省略 seed 時使用基本效果。首次進房後，`Tile.trapped_cache` 保存未開箱的補給數量，成功開箱後歸零。開箱產生獨立的事件通知。

牌組的 RNG 決定房型與事件類別。預覽只顯示傾向與機率，不重抽結果。首次進房的變體、寶箱怪與賭場各用獨立的種子推導結果。一般探險及無盡模式的 `relic` 類別可再抽出遺物、巢穴怪物、霧室或賭場。守衛尚未行動時排除霧室。

`choose_encounter` 處理選項。怪物格擋以毫秒計，`850 ≤ t < 1130` 成功，`955 ≤ t < 1025` 反擊並得 2 補給。賭場分成首次翻牌、是否下注與付費翻牌。霧室把 `fog_turns` 設為 4，視距採曼哈頓距離 2，每次成功建造減一。

### 5.5 HP 與 Supplies API

`Resources(hp, hp_max, supplies, supplies_max=None, supplies_min=0)` 是不可變資料。建構時拒絕非整數（包括 bool）、非正 HP 上限、越界 HP、負 Supplies 下限與越界 Supplies。

| API | 行為 |
|---|---|
| `load_resources(path=DEFAULT_CONFIG_PATH)` | 從 `player.hp_initial`、`hp_max`、`supplies_initial`、選用的 `supplies_max`／`supplies_min` 建立初始值。 |
| `resources.apply(hp_delta=0, supplies_delta=0)` | 回傳新的有界快照。HP 固定下限 0，Supplies 下限預設 0。`supplies_max=None` 表示無上限。 |
| `resources.hp_depleted`／`session.hp_depleted` | HP 為 0 時為 True。純資源物件不判定勝負。`MvpSession` 會轉為 LOST 並停止操作。 |
| `session.resources` | 目前 HP、HP 上限、Supplies 及其上下限，供 HUD 只讀顯示。 |
| `BuildSession(..., resources=None, event_config=None)` | 可注入初始資源與事件設定。預設讀取原型 JSON，重開沿用同一份初始快照。 |

工具、迴路與祭壇獎勵由 session 處理。`Resources` 本身只負責驗證與限制數值。

### 5.6 關卡與目標 API

`SpecialRoom(kind, pos, doors)` 與 `LevelConfig(start, altars, core, first_altar_supplies=1, ..., guard_build_limit=11)` 是不可變資料。`load_level_config()` 讀取 `objectives.start`／`core` 的 `{pos, doors}`、`altars` 的 `[{id, pos, doors}, ...]`、第一座祭壇補給及 `guard.build_limit`。祭壇至少一座，預設兩座。數量、座標、門向與守衛建造門檻皆可調整。

驗證拒絕非 7×7、非整數座標、非布林門向、門朝外、重疊、重複名稱與固定鄰房門牆衝突。潛在路線驗證把空格視為可配置通路：所有祭壇需在不穿過鎖定核心的條件下有潛在路線，核心解鎖後需有潛在路線。這不是牌序或全局可解性保證。`make_board()` 每次建立全新 Tile，核心為 locked，祭壇尚未啟動。

`MvpSession(..., level=None, tools=None)` 預設載入關卡與工具，也保留 `BuildSession` 的 seed、卡片、資源與事件設定注入介面。`activated_altars` 是實際進入過的祭壇 id 集合，與 BFS 可達集合分開追蹤。首次讓祭壇進入可達集合或達到 `guard_build_limit` 時，`guard_wake_reason` 記錄 `altar` 或 `construction`，守衛先出現並預告下一步。`core_unlocked` 只在所有設定祭壇都已啟動時成立。進入核心後的勝負判定依模式而定。第一次啟動祭壇給設定的 Supplies，受上限限制且不重複發放。

### 5.7 工具 API

`ToolRule(cost_supplies, max_uses_per_game)` 驗證正整數費用與非負整數次數。`ToolConfig` 從既有 `items` 中的 `door_seal`、`emergency_chisel`、`medkit` 載入。`tool_uses` 記錄本局成功次數。可花額為 `supplies - supplies_min`，不能靠下限截斷而少付。

| API | 行為 |
|---|---|
| `geometry_preview_with_seal`／`planning_cells_with_seal` | 依封門後 doors 驗證費用、全圖幾何與可規劃位置。不改狀態。 |
| `preview_with_seal(pos, direction)`／`legal_cells_with_seal(direction)` | 在全圖驗證後再要求玩家位於相鄰門對門入口。不改狀態。 |
| `place_with_seal(pos, direction)` | 與建造、自動進房、事件及下一手一起提交費用和次數。失敗完全保留原狀態。 |
| `chisel_preview(source, target)` | 來源須可達。可朝相鄰空格鑿門，或打通兩間可通行房間的共用牆。 |
| `chisel(source, target)` | 在來源開門。若對面已有房間，也開啟對側的門。計費後更新可達性和合法位置，旅人留在原地。 |
| `medkit_preview()`、`use_medkit()` | 檢查終局、待處理遭遇、滿血、費用及次數，成功才扣補給並恢復 1 HP。 |

有現成手牌時，目標解鎖或鑿壁只更新合法位置快照，保留卡片、旋轉與亂數。若原本 blocked 且手牌為空，恢復合法普通建造後才抽新保底手牌。沒有無限重抽。

### 5.8 原子更新與終局

`MvpSession` 的移動、建造、封門建造與鑿壁使用 `_candidate()` 複製會變動的狀態，透過 `dataclasses.replace` 更新不可變資料，在驗證及結算成功後以 `_commit()` 提交。建造後旅人先移入，再比對守衛行動前後的位置。守衛走進旅人剛離開的房間不會造成傷害。

狀態為 `PLAYING`、`WON` 或 `LOST`。`blocked` 只代表沒有普通房可放，不直接結束遊戲。`MvpSession` 在所有祭壇啟動並走入核心時獲勝。一般探險和教學改用下節的撤離條件。無盡模式另以 `EndlessRun.ended` 表示玩家主動結束挑戰。

### 5.9 取寶與崩塌

`ExpeditionSession` 覆寫 `_check_objective()`。進入解鎖核心時設 `treasure_taken`，以 `shortest_path()` 取得回程長度，初始化 `escape_actions_total = max(minimum_escape_actions, 距離 + escape_margin)`（預設 9、3）。取寶保持 PLAYING。攜寶返回 `level.start.pos` 才 WON。成功入房、鑿壁、回復包、開寶箱及事件選擇各計一次撤離行動。封門建造沿用入房流程，避免重複扣除。到零且仍 PLAYING 時 LOST，`loss_reason` 記錄崩塌。最後一步抵達出口 WON，HP 耗盡優先 LOST。`restart()` 清除寶藏、額度與撤離守衛停頓。

取寶時，`_return_gaps()` 依序嘗試移除一至三間普通房，逐次以最短路徑檢查是否仍有繞路。原回程只拆一格，記為 `rebuild_site`，其餘缺口限於旁支。湊入附近的陷落格後總計最多四格。若找不到合適的斷點則保留原路。`escape_route` 僅計入已連通的房間。`escape_trail` 在棋盤副本模擬重建，供路線提示及後續崩塌保護使用。施工格可達時，`_refresh_draw()` 從合法放置清單挑選對應門向，將第 1 張設成平靜房間。

陷落格清空並記入 `fallen`，沿用原有建造規則。施工成功後從 `fallen` 移除該格，保留普通房間。走入未修復的深坑或在裂縫坍塌時踏在該格會退回原先的房間並扣 1 HP。每兩次成功行動重新檢查最多三個預告格。`CollapseEffects` 顯示分岔裂縫、深坑及碎石動畫。守衛命中後朝寶庫退開最多兩格，下一次移動或建造停頓並重新預告。

## 6. 無盡難度與種子

`EndlessRun` 第一層使用原探險種子與初始資源。之後的種子以 `Random(f"endless:{seed}:{number}")` 推導。換層時重讀難度檔並傳入前一層的 `Resources`，敲鐘後增加的生命上限也會保留。`DifficultyError` 會讓介面提示設定有誤，可修正檔案後重試。

`from_floor` 必須從 1 開始遞增。每段的 `variants` 從第一個項目開始逐層循環。`guard_build_limit` 是守衛的建造警戒門檻，提早接通祭壇也會喚醒守衛。各個 variant 可指定 `rubble_count`、`spring_count`（地形目標數量）、`spring_position`（`random`、`near_start`、`far_from_start`）、`chisel_uses` 和 `seal_uses`（每層工具次數）。省略的欄位沿用一般設定。古井遠近按與起點的格數距離選擇，優先保留祭壇及核心的潛在通路。

在難度 JSON 的 `events` 中，`bell_percent` 決定第二層起古鐘取代古井的百分比。`special_weights` 決定抽到「特殊事件」後的結果。`relic` 是遺物、`monster` 是怪物、`fog` 是濃霧、`casino` 是地下賭場。把某項設為 0 即可停用，至少須保留一個正權重。

危險事件乘數為 `1 + (danger_bonus_percent / 100) × d / (d + danger_half_bonus_floors)`，其中 `d` 為樓層減 1。`_floor_cards` 只改變 `danger` 權重，顯示機率時仍須除以該房型的全部權重總和。

## 7. 介面與持久化

- 遊戲以 1280×740 邏輯座標繪製。全螢幕保持比例並置中，滑鼠座標轉回邏輯位置後才判定目標。
- 一般探險監看 `collapse_number`。發生崩塌後的 `QUAKE_MS` 為 220 毫秒，暫停移動和施工。`END_PANEL_DELAY_MS` 為 1000 毫秒，讓勝敗動畫先播放。
- `F2` 切換繁中與英文。繁中使用[完整字型](../assets/fonts/README.md)。英文正文先整行以四倍解析度繪製再縮小，每種大小最多快取 128 筆。翻譯查找保留原字串，英文顯示時再合併多餘空格。
- [音訊來源](../assets/audio/CREDITS.txt)與[素材清單](../assets/audio/sources.json)隨遊戲提供。背景音樂在大廳、探險及換層期間延續，失焦時暫停。音訊裝置無法使用時仍可遊玩。

`main.py` 透過 `pygame.system.get_pref_path("Dungeon Architect", "Dungeon Architect")` 找到使用者偏好目錄。檔案不放在專案根目錄。

| 檔案 | 內容 |
|---|---|
| `language.txt` | 語言偏好。啟動時讀取，正常結束且語言有變動時寫回。 |
| `audio.json` | 背景音樂與音效開關，正常結束時寫回。 |
| `records.json` | `expeditions_won`、`best_escape_left`、`endless_best_floor`、`tutorial_completed`。紀錄檔缺失或無法解析時使用預設值。 |

進行中的棋盤、手牌與撤離進度只保留在執行中的 session。回大廳會取消施工計畫。更換種子會重新建立一般探險狀態並清除目前的無盡挑戰。
