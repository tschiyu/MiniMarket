# V2.4 — 更新交易、健康確認與回滾架構

## 目標與相容性

由目前安裝的 EXE 複製出獨立更新工具，沿用可信任的公開 GitHub Release、`MiniMarket.exe`、`SHA256SUMS.txt`、使用者確認及 SHA-256 / PE 驗證。新協定由 V2.4 的更新工具執行；V2.3 或更舊的工具更新至 V2.4 時仍採舊版替換流程。未來版本須維持 protocol 1 健康確認介面；不相容的新版將因無法回報而回滾。原始碼模式不會自動覆蓋 Git 工作區。

## 流程

```mermaid
flowchart TD
    A[查詢 GitHub 正式 Release] --> B{版本較新 附件完整 使用者確認}
    B -->|否| X[維持原版]
    B -->|是| C[下載並驗證 SHA256 與 x64 PE]
    C --> D[儲存設定 啟動舊版獨立更新工具]
    D --> E[取得 Update Mutex 等待舊程序結束]
    E --> F[再次驗證 EXE 備份 EXE 和設定]
    F -->|失敗| X
    F --> G[原子替換 EXE]
    G --> H[Windows Job Object 啟動新版]
    H --> I[GUI 建立 設定載入 Tk 事件迴圈運作 2 秒 設定寫入]
    I --> J{90 秒內取得正確版本與 token 的健康回報}
    J -->|成功| K[寫入 committed.json 釋放更新鎖]
    K --> L[正常開啟看盤 行情 通知 系統匣]
    J -->|崩潰 逾時 錯誤| M[只停止更新工具啟動的 Job]
    M --> N[校驗並恢復舊 EXE 恢復設定與設定備份]
    N -->|成功| O[重新啟動舊版 記錄回滾]
    N -->|失敗| P[保留備份與暫存 提示人工復原]
```

## 模組與時序

| 模組 | 職責 |
|---|---|
| `mini_market.py` | Tk 主執行緒；保存設定；初始健康確認；等待 commit 後啟動行情與常駐功能；最近更新狀態 |
| `updater.py` | 版本查詢、下載校驗、獨立 helper、EXE 交易、回滾、暫存清理 |
| `update_health.py` | protocol 1 manifest、隨機 token、確認檔、設定快照、結果記錄、Windows Job Object |
| `windows_integration.py` | 既有 SingleInstance；額外更新 Mutex 名稱協調，防止更新期間另開 V2.4+ App |
| `.github/workflows/ci.yml` | Linux 回歸、Windows 原生 Job 測試、打包後實際 EXE 健康確認 smoke test、校驗檔、Draft Release |

Helper 等待舊 App 結束最多 120 秒；原子替換遇檔案鎖定最多重試 30 秒。新版以 CREATE_SUSPENDED 建立程序，加入 Job 後才 ResumeThread，避免 PyInstaller onefile 子程序逃出管理範圍；新版健康等待上限 90 秒，回報後新版等候 helper commit。回滾只停止該 Job，不依名稱殺掉任意 MiniMarket 或 Python 程序。成功時關閉 Job handle 不終止新版。Windows 原生行為仍待 Windows CI / 實機驗證。

健康條件：新版的內部 VERSION 必須等於 Release tag 正規化版本；相同交易 token；Tk 視窗建構及事件迴圈運作約 2 秒、無已發生的 GUI callback 錯誤、無設定復原警告、設定成功寫入。期間先不啟動行情、到價通知、系統匣或下一次更新。成功才開始正常 runtime。此檢查**不代表市場連線、所有 GUI 操作、系統匣及長時間穩定性均通過**。若 commit 後才崩潰，仍需人工復原；不以 API Key 或外部網路成功作為健康門檻。

## 本機資料

```text
安裝資料夾/
├── MiniMarket.exe
├── MiniMarket.exe.bak                 # 上一版 EXE，保留一份
└── .minimarket-update-<random>/
    ├── MiniMarket-updater.exe         # 啟動更新的舊版 EXE 複本
    ├── SHA256SUMS.txt
    ├── transaction.json               # protocol / token / 版本 / digest / repo
    ├── settings-snapshot.json         # 原檔是否存在
    ├── settings.json.before           # 原檔存在才有
    ├── settings.json.bak.before       # 原檔存在才有
    ├── healthy.json                   # 新版回報（若成功）
    └── committed.json                 # helper 確認（若成功）
%LOCALAPPDATA%/MiniMarket/
└── update-result.json                 # 最近結果、版本、repo、原因代碼、時間
```

快照在舊 App 結束後、替換前建立，包含設定和上一份設定備份；不另行讀取 Credential Manager 或環境變數金鑰。請放在個人可寫入、受 Windows 帳戶保護的本機目錄；快照含自選清單等私人資料，不應分享或提交 GitHub。健康完成的暫存資料夾在後續啟動且超過 24 小時才清理；未完成且含設定快照的資料夾保留供人工復原。最近更新結果可在 Ctrl+B 查看；失敗的同 repo 同版本不會在啟動時再次提示，手動檢查仍可重試。

## 失敗與人工復原

1. 更新期間不要關機、移動 EXE、另開舊版本或修改設定檔；若電源中斷、helper 被終止、權限或防毒阻擋，無法保證自動回滾。先確認所有 App 與 updater 都已退出。
2. 保留現有 EXE、`%LOCALAPPDATA%\MiniMarket` 及相關 `.minimarket-update-*` 的完整副本，再依最近的交易資料夾確認對應版本。若已更新多次，固定 `.bak` 可能已覆蓋；請核對對應暫存內的舊版 helper 複本及版本，不盲目替換。
3. 確認 `MiniMarket.exe.bak` 是欲恢復的舊版，複製成 `MiniMarket.exe`。按 `settings-snapshot.json` 中的存在旗標，將對應 `settings.json.before` / `settings.json.bak.before` 恢復至 `%LOCALAPPDATA%\MiniMarket\settings.json` / `settings.json.bak`。原本不存在的檔案應先另行備份新版產物後移除，避免混用新舊 schema。若快照已清理，使用更新前匯出備份；勿覆蓋不確定的資料。
4. 重新執行舊版 EXE，確認清單、分頁、通知與顯示設定。更新紀錄只記最後一次交易，不包含完整長期歷史；未完成狀態會在正常啟動時提示。若出現舊的未完成提示，確認復原完成後可將 `update-result.json` 備份移走。

## 驗收（正式發布前）

- [ ] 由 V2.3 正常升級 V2.4（舊 updater）；保存設定與登入啟動路徑。
- [ ] 由 V2.4 升級帶有相同 protocol 的較新測試 EXE，確認健康回報、commit、恢復看盤。
- [ ] 在隔離測試資料夾驗證新版初始崩潰、90 秒無回報、版本錯誤、設定寫入失敗，均恢復舊 EXE 和設定。
- [ ] 測試 Windows Job Object 及 PyInstaller onefile 父子程序；失敗時不終止其他程序。
- [ ] 更新時重複啟動 V2.4+；確認無設定競爭、回滾後不再自動提示同版。
- [ ] 模擬 EXE 鎖定及磁碟不可寫、異常終止，檢查備份、人工提示及保留材料。
- [ ] GitHub Actions Windows smoke test、正式 Release 附件及 SHA-256 核對；完成實機驗收後才發布。

參考：[Microsoft Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)、[AssignProcessToJobObject](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-assignprocesstojobobject)、[PyInstaller restart](https://pyinstaller.org/en/stable/common-issues-and-pitfalls.html#using-sys-executable-to-spawn-subprocesses-that-outlive-the-application-process-implementing-application-restart)。
