# Changelog

## [2.6.0] - 2026-12-09 (release candidate)

- Added: live ticker right-edge resize grip, live speed slider / draggable numeric value, mouse wheel and keyboard adjustment.
- Improved: responsive compact controls, 350 ms debounced settings persistence, pause rotation during dragging, numeric setting synchronization; no extra market query or full window rebuild.
- Docs: refreshed ticker guide, README, release notes and acceptance checklist; other features unchanged.
- Validation: 183 tests, 180 passed, 3 Windows-specific skipped (Linux/Xvfb, per module); Windows DPI / EXE / real update pending.

## [2.5.1] - 2026-12-05 (release candidate)

- Docs: 濃縮 README、更新實際介面及編號圖解、依操作情境編排完整使用手冊、獨立 Windows 驗收清單。
- Release: 同步 VERSION / maintenance.VERSION 與 RELEASE_NOTES.md；不變更 V2.5.0 功能或依賴。
- Validation: Linux/Xvfb Python 3.13.5 逐模組獨立執行 175 tests: 172 passed, 3 Windows-specific skipped；首次整批遇 Tkinter 清理異常，Windows 實機驗收仍待完成。

## [2.5.0] - 2026-12-05 (release candidate)

- Added: process-local CPU/RAM sampling, bounded REST/WS metrics, Ctrl+P and numeric-only diagnostics export.
- Improved: incremental GUI cells, sparkline/ticker redraw suppression, adaptive queue drain, in-flight REST coalescing and removed-item cache pruning.
- Preserved: V2.4 protocol 1 updater, all market settings and price alerts; no new dependencies.
- Validation: 175 tests, 172 passed, 3 Windows-specific skipped; Windows EXE / live API / long-run acceptance pending.

## [2.4.0] - 2026-12-05 (release candidate)

- Added: 更新交易 protocol 1、設定與 EXE 備份、90 秒健康確認、更新 Mutex、Windows Job Object。
- Added: 初始化失敗自動回滾、最近更新結果、同版失敗避免自動重複提示。
- Build: Windows 原生 Job 測試及打包後 EXE 健康確認 smoke test，通過後才產生發布附件。
- Docs: 完整架設、更新架構、人工復原、驗收清單及 ROADMAP。
- Validation: 160 tests, 157 passed, 3 Windows-specific skipped; Windows frozen smoke test and live API pending.

## [2.3.0] - 2026-12-05 (release candidate)

- Added: REST 逐筆發布、即時通知判斷，K 線單獨合併。
- Added: 選用 Fugle 台股股票／ETF WebSocket、單連線、訂閱上限、逾時重連、REST 備援。
- Added: 一般盤時間估算、DST、跨午夜夜盤、盤外節流及下次排程資訊。
- Docs / Build: 新相依套件、Windows tzdata 收集、README、Release Note、ROADMAP。
- Validation: 144 tests, 142 passed, 2 Windows-specific skipped. Live streaming / Windows / Actions pending.

## [2.2.0] - 2026-12-05 (release candidate)

- Added: Windows Credential Manager 安全保存／讀取／移除金鑰，無明文檔案 fallback。
- Added: 股票跨分頁移動／複製、多選批次管理、20 次本次股票刪除復原。
- Added: 欄位排序、拖曳最小欄寬、每模式命名配置、配置獨立匯入／匯出。
- Docs: 完整架設流程、操作截圖、Release Note、ROADMAP。
- Validation: 130 tests, 128 passed, 2 Windows-specific skipped. Windows / live APIs / Actions pending.

## [2.1.0] - 2026-12-05 (release candidate)

- Added: 本機 Fugle 60 秒滑動額度、可設定 1–2000 次／分鐘，所有網路嘗試及重試納入計數；Fugle / Yahoo 分別冷卻（429 或服務端 Retry-After）。
- Improved: 整批報價優先、輪換查詢起點、依顯示需求查 Fugle K 線；保留搜尋預覽及跨分頁通知、原 60 秒快取。
- Added: Ctrl+I 行情診斷、用量及來源冷卻、逐商品時間與錯誤；顯示 Fugle → Yahoo 原因，保留舊報價保護。
- Docs: 完整架設流程、API 額度與限制、Release Note 及更新 ROADMAP。
- Validation: 116 tests, 115 passed, 1 Windows-specific skipped (Linux/Xvfb); Windows / live APIs / Actions pending.

## [2.0.0] - 2026-12-05 (release candidate)

### Added / Improved
- 直接模式選單與四種快速顯示配置（目前模式獨立保存）。
- 行情 / 顯示 / 工具分類式設定中心，保留原有進階清單、通知、輪播及常駐工具。
- Fugle Key 申請連結、直接行情測試、HTTP 狀態提示及本次套用；不保存秘密。
- GitHub 版本管理未設定時預填 `tschiyu/MiniMarket`，不覆寫既有設定或自動啟用更新。
- 保留原有透明度即時滑桿、資料來源及更新安裝機制；更新 README、截圖及 ROADMAP。

### Validation
- Linux/Xvfb：105 項通過、1 項 Windows 專用測試跳過（共 106 項）；Windows 實機驗收待完成。

## [1.1.2] - 2026-12-05 (release candidate)

### Added / Improved
- 四種顯示模式（Mini / Full / Single / Ticker）新增主視窗透明度滑桿，不需開啟設定。
- 拖動滑桿立即生效，支援 50–100% 透明度及百分比顯示；放開後自動保存，鍵盤調整亦自動保存。
- 四種模式共用原本的透明度設定，重新啟動、切換模式或恢復視窗後保留最後值。
- 調整透明度不觸發行情重新查詢；拖曳時暫停自動輪播，避免操作被切頁打斷。
- 窄版跑馬燈使用精簡滑桿，保留股票顯示空間（420 px 以下隱藏固定查詢時間區）。
- 移除設定視窗內原先需要按儲存的透明度欄位，避免舊值覆蓋即時設定。
- README 同步更新架設流程、操作說明及實際模擬行情截圖；保留 GitHub 自動更新功能。

### Validation
- Linux/Xvfb：96 項通過、1 項 Windows 專用測試跳過；Windows 實際透明效果待驗收。

## [1.1.1] - 2026-12-04 (release candidate)

### Fixed / Improved
- 接受正式 tag 的大寫 V 與小寫 v，保留原始 tag 建立 Release 和下載網址。
- 改善 GitHub HTTP、JSON、網路、版本格式及缺少更新附件的錯誤提示。
- CI 接受 v* / V* tag 並驗證版本，README 補充 Actions、Release 附件與手動更新排查。

### Validation
- Linux/Xvfb：89 項通過、1 項 Windows 專用測試跳過；實際 Windows 自動更新及遠端 Actions 待驗收。

## [1.1.0] - 2026-12-04 (release candidate)

### Added
- Setup.bat：統一 Python/Tk、虛擬環境及 pip 健康檢查、安裝執行與打包依賴。
- 公開 GitHub Release 啟動時選用檢查；確認後下載 Windows x64 EXE，驗證 SHA-256、保留舊版、獨立更新工具替換及重新啟動。
- RELEASE_NOTES.md、正式 tag CI 建立 Draft Release；發布仍需維護者審核。

### Fixed
- 損壞 pip（pip._vendor.rich 缺失）及舊虛擬環境可自動重建；無 pyvenv.cfg 時不擅自刪除資料夾。
- 本機 EXE 打包新增 SHA256SUMS.txt；Start.bat 明確提示先完成 Setup。

### Validation
- 新增更新解析、下載、完整性、替換、還原及設定遷移測試；Windows 真實更新流程、打包及遠端 CI 待驗收。

## [1.0.0] - 2026-12-04 (release candidate)

### Application
- Bounded retry for transient network errors and adaptive delay on failed batches. Keep newer cached quotes and reject older results for alerts.
- Atomic settings write, previous valid backup, corrupt-file preservation, explicit JSON export/import and pre-import backup. Validate imports and preserve legacy migrations.
- Manual public GitHub Release lookup with numeric version comparison and user-confirmed browser opening only.
- Local rotating diagnostic log and settings-save warning; no API keys or URL contents logged.
- Add application PNG / ICO and retain all v0.9 desktop and market features.

### Repository / verification
- Add maintenance module and 11 tests, icon packaging, README and release acceptance checklist.
- Linux/Xvfb: 70 passed, 1 native Windows test skipped. Windows EXE, remote CI, native tray/startup and live quotes remain pending release acceptance.

## [0.9] - 2026-12-04

### Application
- Add Windows system tray with left-click restore, right-click menu, minimize-to-tray and optional close-to-tray.
- Add opt-in per-user Windows sign-in startup and optional startup-to-tray; use absolute paths and HKCU Run.
- Enforce one logical instance per Windows session with named mutex and activation event.
- Keep quotes and all armed alerts active while hidden; pause rendering, ticker animation and page rotation until restore.
- Keep main window accessible when tray initialization fails. Use Tk main-thread queue for tray actions.

### Repository
- Add Windows runtime dependencies, separate Windows integration module, Windows kernel test in CI, and README manual acceptance checklist.

### Verification
- 59 tests passed (48 regression + 11 new, Linux/Xvfb); 1 native Windows test skipped on Linux.
- Windows shell interaction, registry / login, EXE, live quotes and remote GitHub Actions remain unverified.

## [0.8] - 2026-12-04

### Application
- Add optional automatic watchlist page rotation (5–60 seconds; default 15, disabled on upgrade).
- Support all pages or selected stable page IDs in tab order, optional skip-empty and pause-on-hover. Persist preferences and resume on restart.
- Pause rotation during row/window dragging, popup menus and child dialogs. Manual page and mode changes restart the timer.
- Defer automatic switches until an ongoing quote batch completes; retain cross-page alert polling and independent ticker scrolling.
- Add page and ticker menu controls, settings dialog, Ctrl+R and Ctrl+Shift+R.

### Verification
- 48 mocked unit / GUI tests passed (40 regression + 8 new; Linux/Xvfb).
- Windows execution, remote GitHub Actions and live quote access remain unverified.

## [0.7] - 2026-12-04

### Application
- Add one-shot price alerts (>= / <=), cross-page polling, optional bell, non-modal notification and persistent last-trigger state.
- Reject pre-rule, missing, stale, future, trial and incomplete futures-session quotes.
- Add independent column visibility for all four modes, list font size, row padding and sparkline width. Preserve stock order and settings; show horizontal scrollbar for narrow lists.
- Add notification management, pause/rearm/delete and keyboard shortcuts.

### Verification
- 40 mocked unit / GUI tests passed (33 regression + 7 new; Linux/Xvfb).
- Windows execution, remote GitHub Actions and live quote access remain unverified.

## [0.6] - 2026-12-03

### Application
- Add session high/low values and 5-minute close sparklines to mini/full watchlists and search preview.
- Draw previous-close reference line; support Taiwan up/down colors, monochrome, flat/one-point/missing series.
- Reuse Yahoo chart response; fetch Fugle candles for the selected quote session with a 60-second in-memory cache. Validate session date and contract, including overnight futures.
- Preserve quotes when candle retrieval fails; expose chart status and latest bar timestamp in quote details.
- Increase mini/full minimum window widths for new columns; keep single/ticker layouts unchanged.
- Retain v0.5.1 settings, GitHub CI, and watchlist interaction.

### Verification
- 33 mocked unit / GUI tests passed (26 regression + 7 new; Linux/Xvfb).
- Windows execution, remote GitHub Actions and live quote access remain unverified.

## [0.5.1] - 2026-12-03

### Repository / Maintenance
- Convert README and changelog to Markdown.
- Organize existing tests under `tests/`.
- Add Git ignore rules, attributes, contribution and issue/PR templates.
- Add GitHub Actions for mocked tests and Windows x64 EXE artifacts with SHA-256 checksum.
- Pin PyInstaller build dependency and use a local virtual environment for manual builds.
- No changes to `mini_market.py` or quote behavior; preserve existing settings.

### Verification
- Local mocked tests: see README verification section.
- GitHub-hosted workflow, Windows EXE and live quote services are not yet verified.

## [0.5] - 2026-12-03

### Application
+ Show per-symbol quote timestamp in all four display modes (Taiwan time).
+ Compact timestamps show HH:MM today; include date for older quotes.
+ Show row highlight and delete (×) only on mouse hover in mini/full modes.
+ Delete immediately from the active watchlist only; preserve other pages.
+ Add left-side ⋮⋮ drag handles for interactive row reordering.
+ Preserve row order on disk and share order with ticker and single-symbol modes.
+ Defer row redraw while dragging; preserve list scroll position during polling.
+ Keep existing multi-page, search, quote providers and settings.

### Verification
+ 26 mocked unit / GUI tests passed (Linux/Xvfb).
+ Actual Windows runtime, live API access and Windows EXE not verified.

## [0.4] - 2026-12-03

### Application
+ Add multiple named watchlist pages (up to 12, 0–30 symbols per page).
+ Add create, rename, reorder, switch and confirmed delete operations.
+ Add page tabs in mini/full modes and compact page selector in all modes.
+ Add Ctrl+Tab / Ctrl+Shift+Tab page navigation.
+ Add target-page selector in stock search; allow the same symbol in different pages.
+ Migrate legacy items into page 1; persist page names, order and active page.
+ Poll active page only; discard in-flight responses after page switches.
+ Handle empty pages and cancel GUI callbacks on close.

### Verification
+ 21 mocked unit / GUI tests passed (Linux/Xvfb).
+ Actual Windows runtime, live API access and Windows EXE not verified.

## [0.3] - 2026-12-03

### Application
+ Add stock search by symbol or name with quote preview.
+ Add search button / Ctrl+F / ticker context menu / settings search.
+ Add quote preview: previous close, high, low, volume, value, trade time.
+ Add selected item to shared watchlist; save immediately outside settings.
+ Prevent duplicate Taiwan symbols with or without market suffix.
+ Preserve all four display modes and existing settings.

### Market Data
+ Use TWSE / TPEx daily listings for symbol and name discovery only.
+ Add Yahoo search and direct quote fallback, plus index and futures aliases.
+ Display unavailable quote fields as unavailable; no estimated turnover.

### Verification
+ 13 mocked unit / GUI tests passed (Linux/Xvfb).
+ Actual Windows runtime, live API access and Windows EXE not verified.

## [0.2] - 2026-12-03

### Application
+ Add horizontal single-line ticker mode.
  - Borderless window, drag handle and context menu.
  - Continuous right-to-left scrolling with adjustable speed and width.
  - Pause/resume independent of quote refresh.
  - Display symbol name, price, percent change and source/error markers.
  - Preserve ticker offset across quote refreshes.
  - Save ticker mode, position, width and speed.
+ Preserve original mini, single-symbol and full modes.
+ Add mock quote GUI integration test.

### Market Data
+ No change to market data providers or refresh mechanism.

### Verification
+ 5 market unit tests and 1 GUI integration test passed (Linux/Xvfb).
+ Actual Windows runtime and live API access not verified.

## [0.1] - 2026-12-03

- Initial mini, single-symbol and detailed modes, quote polling and local settings.
