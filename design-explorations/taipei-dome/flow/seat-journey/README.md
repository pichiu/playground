# 我的走位軌跡（seat-journey）雛形

輸入座位「列-排」（東半場前面加「東」，例如「東 7-34」），看整場換位置的**總移動距離**、每一段往哪走多遠，並在 3D 場地上看一個大頭小人照順序走一遍；地上每一段換成那一幕的全場隊形地標。
這是設計探索，不是正式功能；既有頁面（entry-animation-v3.1 等）都沒有改。

開法：在 `flow/` 資料夾 `python3 -m http.server`，開 `http://localhost:8000/seat-journey/index.html?seat=5-16`。

畫面上方用大字顯示現在換到哪一幕、往哪走幾公尺；走完最後一段後，大字改成整場總移動距離，鏡頭拉遠看整條路線。左邊面板可以按「收合」縮成一條（網址加 `&panel=0` 一開就收合；`&clean=1` 連「展開」鈕都藏起來，錄影用）。

## 資料從哪來

| 要的東西 | 來源 |
|---|---|
| 西一每個座位每一幕的位置、核心／外環色；每一幕的全場隊形點雲；演出順序 | dome-app 正式 DB 唯讀匯出 `build/formation-db.json`（`flow_seat_marks`、`flow_scene_dots`、`flow_seq_slots`、`flow_scenes`；最後一次上游同步是 10/22） |
| 西二、東一、東二每個座位每一幕的位置、分區、核心／外環色 | 上游 seat-lookup 的 8/2 本機鏡像，用 dome-app 自己的解析器（`extractBundleText`→`buildBundle`→`normalizeScene`、`zoneOf`）匯出成 `build/mirror-0802.json`（上游版本 `TPL-2026-07-22.28`） |
| 東側 10-1 五大洲(台灣) 的位置 | 台北 8/23 定位表（東 1-1 到 16-12，999 人，格式「欄-列」，1 格 1 m），存成 `build/taipei-10-1-0823.tsv`（不進 git）。`formations.py` 用同 ID 的 8/2 位置做仿射擬合換成舞台座標（中位殘差約 3 cm），再吸附到 10/22 點雲；189 人和 8/2 不同，最多差 19 m |
| 9 個樣本座位的曲目、參考格說明 | dome-mcp `flow_positions`，2026-12-14 擷取，`build/samples.tsv` |
| 場地線稿、台南座位白／藍衣 | `../entry-animation-v3.1/data.json` |
| 3D 小人比例、步態 | `../entry-animation-v3.1/build/diorama.src.html` 的 FIG 與 GAIT（單一個、放大 2.6 倍） |

上游 seat-lookup 在 11/16 下線，8/2 鏡像是目前唯一有東側與西二逐人資料的來源。兩個匯出檔各有幾 MB，不進 git（`.gitignore`），放在 Pi 的 Google 雲端硬碟「我的雲端硬碟/seat-journey-export」。放進 `build/` 後在本資料夾重跑：

```
python3 -I build/build.py data.json
```

`build/formations.py` 把座標換成本頁平面圖 (X,Y)=(fy,−fx)，以 Int16 ×1000 打包（與 dome-app `flowMapPack` 同格式），寫進 `data.json` 的 `formation`；頁面在瀏覽器裡解開、即時算每個座位的軌跡。

## 怎麼算

- **距離**：每一段＝前後兩個位置的直線距離 × 7.604 m（舞台圓 r=1），四捨五入到一位小數；**總距離**＝各段加總。方位（甲舞台／法師區／東／西與斜向）、向內／向外的判斷照 dome-app `src/lib/flowMove.ts`。
- **段落**：照 dome-app 的演出順序 `flow_seq_slots`，並照公開走位頁拿掉法船 05-1、05-2 兩段（`PUBLIC_HIDDEN_FLOW_SEQ_NOS`），共 18 段，和 `flow_positions` 一致。
- **檢核**：用 DB 座標重算 9 個樣本座位，和 `flow_positions` 的 moveM 逐段比，每段最多差 0.1 m（只是四捨五入），場次與方位都一致（`data.json` 的 `meta.checkSummary.dbVsFlowPositionsMaxDiffM`）。樣本座位地上的線也改用 DB 的精確座標。
- **東側、西二**：位置用 8/2 鏡像，順序照 10/22；東 1-1 到 16-12 的 10-1 改用台北 8/23 定位表，10-2 還是 8/2；鏡像沒有 09-1 慈誠，這一段跳過，所以是 16 段。西一在兩份資料裡比對過，8/2 與 10/22 的位置幾乎一樣（只有 02 行願千手有 0.4 m 內的微調），但東側之後有沒有改無從確認，頁面一律標「僅供概估」。
- 小人步速是示意（約 4 m/s 動畫秒），每段停留約 1 秒；小人一律**面向甲舞台**，換位時側走或倒退；鏡頭預設在小人身後往甲舞台看。

## 地面的地標

- 色票、中心符號（千、思、四、文、法船、大船師、教育、地球）、核心色（紅／綠）、外環色（藍／白）照 dome-app `src/lib/flowMarker.ts` 與 `flowMarkerCanvas.ts`；基本隊形是方形。自己那一枚放大、外面加一圈珊瑚色。
- **查西一座位**：地上是 dome-app 10/22 的全場隊形（每幕 5288 個位置，09-1 是 5932 個）。點雲本身沒有座位編號，所以核心／外環色這樣配：西一用 DB 的；其他位置若和 8/2 鏡像同一點，就用鏡像的色；對不上的（8/2 之後改過的位置，例如 02 有 503 個、10-2 有 221 個、09-1 東側幾乎全部）只畫隊形色，頁面會寫出有幾個。
- **查西二、東一、東二座位**：地上的隊形也用 8/2 鏡像，和自己的位置同一版。

## 東二夥伴（座位在東側、來西一支援）

- dome-app 匯入時只留西一（`src/import/flowImport.ts` `seatMarkRows()`；`src/lib/flowSeatMap.ts` 的 `FLOW_SIDE` 固定 'L'），所以 dome-app 與 `flow_positions` 都查不到東側。這頁改用 8/2 鏡像補上：輸入「東 7-34」就能看，頁面會說明資料是 8/2 版。
- 如果夥伴現場是**頂一個西一座位**跟著那格走，直接輸入那個西一座位（例如 7-22），用的是 10/22 的資料。

## 目前限制

- 東側與西二是 8/2 舊版，僅供概估；少了 09-1 這一段。
- C 組沒有走位資料。
- `samples.tsv` 裡少數段落的 tracks 清單太長，縮成主要曲目名（只影響說明文字）。
- `data.json` 約 1.4 MB（含全場隊形與每人位置）。

## 下一步（建議，未動 dome-app）

- 東側若要最新版，需要上游 10/22 之後的完整資料；上游已下線，目前沒有來源。
- 或把這頁直接做進 dome-app 的 `/p/flow`，西一直接讀 DB。
