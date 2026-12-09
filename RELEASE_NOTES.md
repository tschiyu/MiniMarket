# Mini Market V2.6 (v2.6.0)

## Added / Improved

- 新增跑馬燈右端 ↔ 寬度拖曳把手，直接左右拉伸視窗，立即套用；寬度 320–2400 px（受螢幕限制），維持單行高度。
- 新增即時速度滑桿與速度數字（15–180 px/s，預設 55）；支援直接拖曳速度數字、滑鼠滾輪與方向鍵。
- 窄於 420 px 時使用精簡速度數字控制，拉寬後自動顯示滑桿；固定查詢狀態於 560 px 起顯示。
- 寬度及速度放開即保存，或停止調整約 350 ms 自動保存；切換模式及重新啟動後保留。
- 調整時不重新查詢行情、不重建主視窗，拖曳期間暫停分頁輪播；保留透明度、視窗置頂及原有捲動暫停狀態。
- 保留設定中心的精確數值輸入，與主視窗控制同步。
- 更新 README 最新功能、圖文操作指南、驗收清單、CHANGELOG、ROADMAP 及測試。

## Compatibility / Installation

- 沿用 V2.5.1 行情、效能診斷、Windows 常駐及 GitHub 更新回滾協定；無新增第三方執行依賴。
- 保留既有自選清單、分頁、Fugle API Key、到價規則與個人設定。
- Source Code：Python 3.12 x64 → `Setup.bat` → `Start.bat`；打包執行 `Build_EXE.bat`。
- Release 附件：`MiniMarket.exe`、`SHA256SUMS.txt`。發布後可由舊版 `Ctrl+B` 檢查並安裝更新。

## Validation / Known Limitations

- 183 automated tests: 180 passed, 3 Windows-specific skipped (Linux/Xvfb, Python 3.13.5, 19 modules run independently).
- 8 項新增測試涵蓋寬度拖曳、調速、窄版配置、自動儲存、重啟、設定同步、動畫及不觸發額外查詢。
- Windows 原生 EXE、高 DPI、多螢幕、實際行情、遠端 Actions、端對端更新及長時間常駐待驗收；本包為發布候選原始碼。
- 本次依需求聚焦跑馬燈操作，正式交易日曆、WebSocket 訂閱分配及發布信任強化移至後續版本。
