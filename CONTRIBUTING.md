# 維護與開發規範

1. 從 `main` 建立分支，例如 `feature/sparkline` 或 `fix/quote-time`。
2. 修改 `mini_market.py`；新增或更新 `tests/` 的對應測試。
3. 在圖形桌面執行 `python -m unittest discover -s tests -v`，或 Linux 使用 `xvfb-run -a python -m unittest discover -s tests -v`。
4. 更新 `CHANGELOG.md`；使用方式變更時同步更新 `README.md`。
5. 開啟 Pull Request，確認 CI 測試及 Windows EXE 打包成功再合併。

行情測試應使用 mock，不需要真正的 API Key，不應對真實資料商發送大量請求。對行情時間、來源、延遲與錯誤狀態的修改不可將查詢時間冒充成交時間，也不可填入虛構行情。

設定格式變更應保留舊版遷移路徑，測試空分頁、跨分頁同商品與排序。不要提交個人設定、密鑰或 EXE 至 Git；EXE 使用 Actions Artifacts 或 GitHub Releases 發布。尚未選定授權前，不視為已授權第三方重散布。

## 版本發布

更新 `VERSION`、`maintenance.VERSION`、`CHANGELOG.md`、`RELEASE_NOTES.md`、README 版本號後提交。建立 `vX.Y.Z` tag（建議小寫 v，亦支援大寫 V），推送到 GitHub。確認該 tag 的 Actions 成功後下載 Windows artifact，CI 會為正式 tag 建立 Draft Release，確認 EXE 和 SHA256SUMS.txt 附件及 RELEASE_NOTES.md 正確後手動發布（或手動建立）。發佈前應在 Windows 實機執行及檢查來源條款。

分時資料修改請驗證來源時間、日夜盤日期、合約識別、缺值及快取行為；分時失敗不得覆蓋成功報價。README 截圖使用模擬資料。

到價通知須驗證來源時間、建立時間、失敗及試撮報價、跨分頁去重、一次性觸發與保存狀態；欄位設定須驗證四種模式及刪除／排序。不可將模擬或舊報價當成新成交。

輪播修改須驗證穩定分頁 ID、順序、空頁、設定遷移、四種模式與單一 Tk 計時器生命週期；操作期間暫停，不可因自動切頁丟棄尚未完成的報價批次，也不得停止其他分頁的到價規則。

Windows 常駐功能請保持 Tk 主執行緒與系統匣執行緒分離；新增測試使用模擬 tray / registry，不改開發機真正的登入啟動項目。Windows kernel 測試使用隨機命名物件。正式發布前須完成 README 的實機驗收及第三方依賴授權檢查。


v1.0 維護功能須測試有限重試、整批失敗退避、舊報價不覆蓋、原子寫入失敗、損壞復原、匯入驗證及正式版本數字比較。v1.1 更新安裝必須由使用者確認、僅使用信任的公開 Repository 正式 Release，驗證下載大小、SHA-256 與 PE x64 格式後才能替換。不得自動執行未驗證附件或覆寫原始碼。正式發布前確認 `VERSION` 與 `maintenance.VERSION` 一致、README、CHANGELOG、CI 及 Windows 驗收清單，並更新 RELEASE_NOTES.md。正式版本 tag CI 建立 Draft Release，維護者完成驗收後才手動發布。

透明度修改須驗證四種模式的滑桿、即時 alpha 設定、延遲合併寫入、滑鼠放開保存、輪播暫停、窄版跑馬燈、舊設定相容與結束保存；Linux/Xvfb 不代表 Windows 合成器半透明效果已驗收。

V2.0 UI 修改須驗證四種模式直接選擇、精簡配置隔離、設定中心分類與關閉生命週期、自訂更新間隔、API Key 測試無 fallback 及金鑰不保存、Repository 預填不自動寫入。新增功能先參考 `docs/ROADMAP.md`，API 限流自 V2.1 實作；WebSocket 另行開發及驗收。

V2.1 行情修改須從共用 data_request 入口計數，不能繞過本機限流；驗證並行 admission、Retry-After、網路重試、依需求 K 線、搜尋預覽、純通知商品、來源切換及設定遷移。不記錄金鑰或原始遠端錯誤內容。測試使用 mock，不消耗真實額度。

V2.2：金鑰只能以明確使用者操作寫入 Credential Manager，禁止寫入 JSON、匯出或 log；原生測試必須使用獨立測試名稱且清除認證。驗證跨頁移動／複製整批檢查、復原容量與重複衝突、欄位順序遷移、最小欄寬及個人配置合併。

V2.3：新增 `realtime.py`；串流 worker 禁止直接操作 Tk，所有事件需驗證 generation、商品及成交時間；不得將金鑰或原始錯誤訊息寫入 Log。測試採 fake socket、模擬行情與時鐘，驗證逐筆通知、K 線合併、REST fallback、跨午夜與 DST。Windows CI 安裝 tzdata 並打包資料。

V2.4：更新協定 1 由目前安裝的 helper 控制，後續新版必須保留 `--update-health <stage> <token>` 及 matching healthy / committed 回報。更新成功前不啟動行情及到價通知。修改更新流程必須驗證版本／token、備份、回滾、更新鎖、原生 Job Object 與 frozen smoke test，禁止以程序名稱終止任意程序。詳見 [更新架構](docs/UPDATE_ARCHITECTURE.md)。本機實機測試使用隔離資料夾及測試設定，勿在正式個人資料執行故障注入。

V2.5：效能統計必須使用固定白名單與有界歷史；不可在 Log / 診斷匯出金鑰、私人股票資料或原始 URL。修改 GUI 請驗證局部更新、拖曳、切頁、通知及系統匣。`python -m tests.benchmark_gui` 僅為模擬 GUI 微型量測，不取代 Windows 長時間驗收。

V2.6：跑馬燈調寬及調速應即刻套用、延遲合併寫入，放開保存；不可重建主視窗或觸發額外行情請求。測試窄版、拖曳中輪播保護、原位置與高度、模式切換、重啟及 Windows DPI／多螢幕。
