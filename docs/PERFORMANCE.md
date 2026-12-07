# V2.5 — 效能量測與長時間常駐驗收

## 架構與量測定義

- `performance.py`：固定欄位、鎖保護的累計統計；各來源最近 256 筆請求延遲；`Inflight` 只共享同時執行的相同 URL/headers 網路請求，結果各自複製，失敗後可重新查詢；不保留長期網路快取。原始 headers 和 URL 不進入統計，僅在執行中的 digest 索引使用。
- `mini_market.py`：清單結構相同時保留 Tk 元件、只改變動欄位；分時走勢只在資料／顏色改變時繪製。切頁／模式／欄位結構等仍會重建。
- REST pump 256 / WS 500 每輪處理上限，積壓改 15 ms，活動 150 ms，閒置可見 350 ms／常駐 500 ms。保留 V2.3 逐筆通知。現有 WS 佇列過載保護不變。
- CPU：`process_time` delta / monotonic delta，單一邏輯核心 100%；Windows RAM：`K32GetProcessMemoryInfo` WorkingSetSize，Linux `/proc/self/statm` RSS。只代表本 GUI 程序，並非整個 PyInstaller 程序樹。每 5 秒取樣，120 點及本次取樣峰值，非 OS 真實瞬間峰值。
- 診斷報告只匯出數值與版本等白名單欄位，不匯出歷史原始價格、設定或 Log；由使用者自行選擇本機檔案。
- 參考 Windows API：[GetProcessMemoryInfo](https://learn.microsoft.com/en-us/windows/win32/api/psapi/nf-psapi-getprocessmemoryinfo)、[PROCESS_MEMORY_COUNTERS](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters)。

## 自動化測試

`python -m unittest tests.test_v25.PerformancePolicyTest -v`；GUI 測試須有圖形桌面，完整回歸 `python -m unittest discover -s tests -v`。

## 模擬微型測試（非 Windows 資源實測）

執行 `python -m tests.benchmark_gui`；Linux 使用 `xvfb-run -a -s '-screen 0 1280x1024x24' python -m tests.benchmark_gui`。

場景：10 檔模擬商品、迷你走勢欄位、每次只變一個價格、30 次 draw + Tk idle flush、重複三次。無行情網路與實際串流。V2.5 最終測試 0.0087 / 0.0118 / 0.0077 秒；三輪元件皆保留。V2.4 在 30 檔及縮小為 10 檔的比較場景逾時，無有效基準時間；不得據此計算改善倍數。此結果僅用於確認局部更新的機制，不能外推 Windows CPU/RAM 或實際行情延遲。

## Windows 驗收建議（尚未執行）

使用同電腦、同 Python/EXE、同 DPI 與相同清單分別量測 V2.4 與 V2.5。先確保 V2.4 舊版完全結束；建議隔離安裝及設定。記錄 Windows 工作管理員全部相關程序與 Ctrl+P GUI 程序統計。建議每個模式 30 分鐘、長跑 8–24 小時，不同時執行兩版本查詢 API。

| 情境 | 驗收條件（目標，非實測） |
| --- | --- |
| 10–30 檔精簡／走勢／詳細 | 報價正確、僅變更欄位、hover / 拖曳 / 欄寬不失效 |
| 跑馬燈、暫停及恢復 | 無明顯卡頓、動畫暫停不持續 30fps、行情報價更新正常 |
| 系統匣、REST / WS、跨頁通知 | 監控與通知保持運作；GUI 無重繪、空閒 pump 減少 |
| 斷網與 429、重新連線、F5 | 無額度繞過、不重複通知、不遺失舊有效資料 |
| 8–24 小時 | 記錄 CPU 平均/峰值、RAM 起始/終點與趨勢、REST 成功/失敗、WS 重連；無持續不合理成長或佇列積壓 |
| GitHub V2.4→V2.5 | 實際 EXE 正常健康回報、設定保留、故障回滾（隔離測試） |

未導入完整交易所日曆、跨頁 WS 公平分配及更新簽章；列入後續 ROADMAP。
