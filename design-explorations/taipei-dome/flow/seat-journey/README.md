# 我的走位軌跡（seat-journey）雛形

輸入座位「列-排」，看整場換位置的**總移動距離**、每一段往哪走多遠，並在 3D 場地上看一個大頭小人照順序走一遍。
這是設計探索，不是正式功能；既有頁面（entry-animation-v3.1 等）都沒有改。

開法：在 `flow/` 資料夾 `python3 -m http.server`，開 `http://localhost:8000/seat-journey/index.html?seat=5-16`。

## 資料從哪來

| 要的東西 | 來源 |
|---|---|
| 每一段的幕名、方向、公尺（moveM）、參考格與偏移 | dome-mcp `flow_positions`（= dome-app `/p/flow` 同一份資料），2026-12-14 擷取，存在 `build/samples.tsv` |
| 場地線稿、參考格座標、台南座位白／藍衣 | `../entry-animation-v3.1/data.json`（`persons` 西一＋`others` 西二／東一／東二） |
| 3D 小人比例、步態 | `../entry-animation-v3.1/build/diorama.src.html` 的 FIG 與 GAIT（單一個、放大 2.6 倍） |

`build/build.py` 把兩者合成 `data.json`：`python3 -I build/build.py data.json`（在本資料夾下執行）。

## 怎麼算

- **總距離**＝各段 `moveM` 加總（dome-app 由每段精確 fx/fy 算的公尺，一位小數）。畫面上的總數只用這個，不用重建的線。
- **地上的線**：TSV 不給座標，只給「參考格 gateCell＋偏移文字」。位置＝參考格中心＋偏移（八方位、公尺 ÷ 7.604）。
  座標系與 dome-app 相同：平面 (X,Y)=(fy,−fx)，舞台圓 r=1，1 單位 ≈ 7.604 m；甲舞台＝fy 減、法師區＝fy 加、東＝fx 加、西＝fx 減。
- **檢核**（`data.json` 的 `checks`）：重建線長對 moveM 平均差 0.08 m、最大 2.09 m；最大差都在標「僅供概估」的遠偏移段（1-16 第 6–9 段）。到舞台圓心距離對 stageM 最大差 2.66 m。
- 小人步速是示意（約 4 m/s 動畫秒），每段停留約 1 秒；不是現場速度。
- 小人一律**面向甲舞台**（平面 −X，同 diorama 的 DONE_FACING），換位時側走或倒退、臉不轉；鏡頭預設在小人身後往甲舞台看。

## 地面的地標

- 每一段換到那一幕的地標：色票、中心符號（千、思、四、文、法船、大船師、教育、地球）、核心色（紅／綠）、外環色（藍／白）都照 dome-app `src/lib/flowMarker.ts` 與 `flowMarkerCanvas.ts`；基本隊形是方形。
- **自己那一枚**一定完整：核心色、外環色取自走位資料，外面加一圈珊瑚色。
- **全場其他人的地標**要另外的資料：`build/dump-landmarks.ts` 用 dome-app 的解析器從上游 seat-lookup 抓每一幕全場位置與核心／外環色，存成 `build/landmarks.json` 後重跑 `build.py`，頁面就會每段換成整個隊形的地標。
  這個 session 連不到上游，所以目前沒有這份檔：基本隊形先用場地格畫全場位置（只有隊形色），其他幕先只畫自己那一枚。

## 目前限制

- 只先放 9 個西一座位：5-16、1-16、1-22、10-19、20-16、27-22、36-18、45-20、7-22。其他西一座位可在頁面「貼上走位查詢的結果」貼 `flow_positions` 的 TSV。
- `samples.tsv` 裡少數段落的 tracks 清單太長，縮成主要曲目名（只影響說明文字，不影響位置與距離）。
- C 組沒有走位資料。
- 東半場（東一／東二）只有基本隊形的格位，可以在場上標出座位在哪，但沒有逐段走位，算不出距離和軌跡（見下）。

## 東二夥伴（座位在東側、來西一支援）能不能補

- 上游 seat-lookup 的 BUNDLE（dome-app 夜間匯入抓的同一份）每一場都有**兩側** side L／R 的位置，fixture 也看得到 side R。
- dome-app 匯入時只留西一：`src/import/flowImport.ts` `seatMarkRows()` 跳過 side≠L、非 00 場只留 zone＝西一；`src/lib/flowSeatMap.ts` 的 `FLOW_SIDE` 固定 'L'；`flow_positions` 也只收排 16–22，所以 東 7-34、東 7-30、東 7-51 都查不到，西 7-22 查得到。
- 要補：匯入多留 side R（與西二）的 marks、場次 00 多留整個 side R 當參考格；`flow_positions`／`/p/flow` 加 side 參數（「東 7-34」→ side R）；FLOW_SIDE 改成人員屬性。表結構本來就以 (scene, markId, side) 為鍵。教材目前只落西一，東側的教材要另外確認。
- 如果夥伴現場是**頂一個西一座位**跟著那格走，直接輸入那個西一座位就能看，不用補資料。

## 下一步（建議，未動 dome-app）

- dome-app 開一支公開 JSON 端點（例如 `/api/public/flow-path?seat=`），回每段精確 fx/fy 與 moveM，頁面改讀它：所有座位都能查，線也會是精確位置。
- 或把這頁直接做進 dome-app 的 `/p/flow`。
