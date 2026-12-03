## Mini Market v1.1.0

本版以 v1.0.0 為基礎，保留台股、美股、台指期、大盤、自選分頁、跑馬燈、到價通知、分時走勢及 Windows 常駐功能，重點改善首次安裝與版本更新流程。

### Added
- 新增 `Setup.bat`：自動檢查 Python / Tkinter、建立 `.venv` 並安裝執行依賴。
- GitHub Release 版本檢查：可選擇每次啟動時自動檢查正式版本。
- Windows x64 單檔 EXE 支援確認後自動下載、SHA-256 驗證、替換及重新啟動。
- 更新時保留上一版 `MiniMarket.exe.bak`；啟動命令失敗時嘗試自動還原。
- GitHub Actions 在正式版本 tag 的測試與打包成功後建立 Draft Release，供維護者驗收與發布。

### Fixed / Improved
- 修正 `.venv` 內 pip 不完整（例如 `ModuleNotFoundError: pip._vendor.rich`）造成 Build 失敗：檢查 pip 及安裝命令是否正常，必要時重建虛擬環境。
- `Build_EXE.bat` 與 `Setup.bat` 共用安裝檢查，並輸出 `SHA256SUMS.txt`。
- README 新增完整架設流程、GitHub 上傳、正式 Release、更新設定與故障排除說明。
- 自選清單、分頁、到價規則、顯示偏好及 Windows 常駐設定維持原本本機儲存位置。

### Upgrade / Installation
- 首次使用或由 v1.0.0 升級：下載本版 EXE 與校驗檔，結束舊 App 後替換 EXE；若使用原始碼，安裝 Python 3.12 x64 後執行 `Setup.bat` → `Start.bat`，或直接執行 `Build_EXE.bat`。
- 使用 `Ctrl+B` → 輸入公開 Repository 的 `owner/repository` → 儲存更新設定或檢查更新。可啟用啟動時自動檢查；更新安裝仍需確認。
- 自動安裝僅適用原名 `MiniMarket.exe` 的 Windows 單檔版，且其資料夾可寫入；正式 Release 必須附上 `MiniMarket.exe` 及 `SHA256SUMS.txt`。原始碼模式只提供 Release 連結，不會覆寫 Git 專案。
- 更新前建議匯出設定。只使用自己信任的 Repository；校驗值並非數位簽章，EXE 尚未簽章。更新重啟期間會短暫中斷行情及通知。

### Validation / Known Limitations
- 本包為待實機驗收的發布候選；Linux 模擬行情及 GUI 自動化測試共 85 項通過，1 項 Windows 專用測試跳過。Windows 原生更新替換、重新啟動、實際行情及遠端 Actions 尚待驗證。
- 自動復原限於啟動命令失敗；新版啟動後才發生崩潰時，須手動由 `.bak` 還原。
- Private Repository 不支援無 Token 的 App 更新查詢。建議維持 Private 原始碼，若需無 Token 自動更新，另建經授權審查的公開發行 Repository。
