## Mini Market v1.1.2

### Added / Improved
- 四種顯示模式（Mini / Full / Single / Ticker）新增主視窗透明度滑桿，不需開啟設定。
- 拖動滑桿立即生效，支援 50–100% 透明度及百分比顯示；放開後自動保存，鍵盤調整亦自動保存。
- 四種模式共用原本的透明度設定，重新啟動、切換模式或恢復視窗後保留最後值。
- 調整透明度不觸發行情重新查詢；拖曳時暫停自動輪播，避免操作被切頁打斷。
- 窄版跑馬燈使用精簡滑桿，保留股票顯示空間（420 px 以下隱藏固定查詢時間區）。
- 移除設定視窗內原先需要按儲存的透明度欄位，避免舊值覆蓋即時設定。
- README 同步更新架設流程、操作說明及實際模擬行情截圖；保留 GitHub 自動更新功能。

### Upgrade / Installation
- v1.1.1 使用者可在 `Ctrl+B` 設定 `tschiyu/MiniMarket` 並檢查正式 Release，確認後更新。需附上同一版本的 `MiniMarket.exe` 與 `SHA256SUMS.txt`。
- 原始碼：安裝 Python 3.12 x64，執行 `Setup.bat` → `Start.bat`，或執行 `Build_EXE.bat` 打包。
- 原本的自選清單、分頁、到價規則及個人設定均可沿用。

### Validation / Known Limitations
- Linux/Xvfb：96 項自動化測試通過，1 項 Windows 專用測試跳過。
- Windows 實際視窗透明效果、EXE 打包、自動更新、正式行情及遠端 Actions 仍待驗收。ZIP 不含預先編譯 EXE。
