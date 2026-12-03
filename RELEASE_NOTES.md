## Mini Market v1.1.1

修正 v1.1.0 在 GitHub 最新正式 Release 使用大寫 V（例如 V1.1.0）時的版本檢查 ValueError。保留既有看盤、設定與自動更新功能。

### Fixed / Improved
- 支援 `V1.1.1`、`v1.1.1` 及 `1.1.1` 正式數字版本解析；保留 GitHub 原始 tag 大小寫以建立正確下載網址。
- 改善 GitHub 更新檢查診斷，區分 HTTP 狀態、網路失敗、JSON 或版本格式異常。
- 若新版 Release 缺少 `MiniMarket.exe` 或 `SHA256SUMS.txt`，提示缺少或不符合規格的附件，禁止自動安裝。
- GitHub Actions 支援大小寫 V tag，README 補充架設、Actions、Release 附件與故障排除流程。

### Upgrade / Installation
- 原始碼：安裝 Python 3.12 x64，執行 `Setup.bat` → `Start.bat`，或執行 `Build_EXE.bat` 打包。
- v1.1.0 可檢查小寫 `v1.1.1` 正式 Release；若無法更新，結束舊 App 後手動替換已驗證的新版 EXE。
- `Ctrl+B` 設定公開、信任的 Repository（例如 `tschiyu/MiniMarket`）。Release 需附上同一版本 `MiniMarket.exe` 與 `SHA256SUMS.txt`。保留本機設定、分頁及到價通知。

### Validation / Known Limitations
- Linux/Xvfb 模擬行情與 GUI 測試 89 項通過，1 項 Windows 專用測試跳過。
- Windows 實機更新與正式行情、遠端 Actions 待驗收。ZIP 不含已編譯 EXE；原始碼模式不會自動覆寫 Git 專案。
- 自動安裝仍需使用者確認；SHA-256 為完整性驗證，非作者簽章。
