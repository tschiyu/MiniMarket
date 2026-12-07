## Mini Market V2.5.1 (v2.5.1)

### Documentation / Improved

- 重新整理 README，濃縮首頁功能介紹及快速開始，改依實際操作情境編排，不再逐版堆疊歷史功能。
- 更新至 V2.5.1 實際介面，新增主視窗編號圖解與完整操作截圖，涵蓋四種模式、搜尋、分頁管理、輪播、欄位配置、通知、行情策略、API Key、常駐、效能診斷及版本更新。
- 整合 Python 安裝、Setup.bat、Start.bat、Build_EXE.bat、GitHub Release 發布與自動更新教學。
- 獨立整理 Windows 發布前驗收清單，保留效能、更新架構及 Roadmap 專項文件。
- 同步更新版本識別（2.5.1）、CHANGELOG 及 Release Note；沿用 V2.5.0 行情與 App 功能，無新增第三方依賴。

### Installation / Upgrade

- EXE：從正式 Release 下載 MiniMarket.exe 與 SHA256SUMS.txt，校驗後執行。
- Source Code：Python 3.12 x64 → Setup.bat → Start.bat；或 Build_EXE.bat 打包。
- Repository：tschiyu/MiniMarket；Ctrl+B 檢查更新，V2.5.0 → V2.5.1 維持 protocol 1 健康確認與回滾協定。
- 保留既有自選清單、個人設定及安全保存的 Fugle Key。

### Validation / Known Limitations

- 175 tests: 172 passed, 3 Windows-specific skipped（Linux/Xvfb、Python 3.13.5，逐模組獨立執行；首次整批執行遇 Tkinter 跨執行緒清理異常，未修改 GUI 程式）。
- 圖片以 V2.5.1 在 Linux/Xvfb 執行，使用模擬行情／設定；非 Windows 實機驗證。
- Windows EXE、正式行情、長時間常駐、實際更新回滾及遠端 Actions 尚待驗收。本包為發布候選原始碼，不含預編譯 EXE。
