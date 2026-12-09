# Mini Market

![Version](https://img.shields.io/badge/version-2.6.0-blue) ![Platform](https://img.shields.io/badge/platform-Windows-0078D4) ![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)

**輕量化 Windows 桌面看盤工具｜台股・美股・台指期・大盤指數**

在小視窗內查看自選行情，支援即時串流（依行情權限）、單行跑馬燈、透明度調整、到價通知及系統匣常駐。無須開啟大型看盤網站，也不提供交易下單。

![Mini Market 迷你模式](docs/images/v251/main.png)

[下載 EXE / Releases](https://github.com/tschiyu/MiniMarket/releases) · [功能總覽](#1-功能總覽) · [架設流程](#2-架設流程) · [完整使用說明](#3-完整使用說明) · [GitHub 更新](#4-github-版本更新與維護) · [故障排除](#5-資料保存與故障排除)

> **V2.6（v2.6.0）— 跑馬燈即時調整版（發布候選）**。直接拖曳右端 ↔ 調整寬度、使用速度滑桿或拖曳速度數字即時調速，放開自動保存。沿用 V2.5.1 的行情及效能、更新回滾架構。本文使用 V2.5.1 未變更介面及 V2.6 新介面的 Linux/Xvfb 模擬行情截圖；Windows 字型、DPI、透明效果及系統匣可能不同。

## 1. 功能總覽

| 功能 | 說明 |
| --- | --- |
| 多市場行情 | 台股、ETF、美股、指數、台指期；Fugle / Yahoo Finance |
| 四種顯示模式 | 迷你、詳細、單檔、單行跑馬燈（直接拉伸寬度、即時調速）；置頂、50–100% 透明度 |
| 自選股票 | 代號／名稱搜尋、最多 12 個分頁（各 30 檔）、拖曳、跨頁移動／複製、刪除復原 |
| 個人化 | 快速顯示配置、欄位順序、欄寬、字體、命名配置、分頁輪播 |
| 即時行情 | REST 逐檔更新、選用 Fugle 台股 WebSocket、REST 備援、一般盤外節流 |
| 行情資訊 | 價格、漲跌、高低、5 分 K 走勢、來源與行情時間 |
| 常駐與提醒 | 系統匣、登入啟動、單一執行個體、跨分頁到價通知 |
| 效能與安全 | 局部 GUI 更新、相同並行請求合併、額度控管、CPU/RAM 診斷、安全金鑰儲存 |
| 版本管理 | 設定備份、GitHub Release 檢查、確認後更新、健康確認與失敗回滾 |

## 2. 架設流程

### 2.1 快速開始（選擇一種即可）

| 使用方式 | 步驟 |
| --- | --- |
| **直接使用 EXE（推薦）** | [Releases](https://github.com/tschiyu/MiniMarket/releases) → 下載 `MiniMarket.exe` 及 `SHA256SUMS.txt` → 校驗 → 執行；不需 Python |
| 使用原始碼 | 安裝 Python → 解壓專案 → `Setup.bat` → `Start.bat` |
| 自行打包 EXE | 安裝 Python → 解壓專案 → `Build_EXE.bat` → `dist\MiniMarket.exe` |

若尚無正式 Release，請由原始碼打包，或從已通過的 GitHub Actions 取得 EXE artifact。本 ZIP 不含預編譯 EXE。

### 2.2 安裝 Python（原始碼／打包使用者）

1. 前往 [Python for Windows](https://www.python.org/downloads/windows/)，下載 Python **3.12 x64** 安裝程式（專案要求 3.10+，建議 3.12）。
2. 安裝時勾選 Add python.exe to PATH，保留 pip、Python Launcher、Tcl/Tk and IDLE；如公司電腦有限制，請依管理政策安裝。
3. 重新開啟 Windows CMD，確認環境：

```bat
py -0p
py -3.12 --version
py -3.12 -m pip --version
py -3.12 -c "import tkinter; print(tkinter.TkVersion)"
```

若只有其他支援版本，使用 `py -3` 或 `python` 確認。

### 2.3 取得專案與安裝環境

將 `MiniMarket_v2.6.0_GitHub.zip` 解壓至可寫入的資料夾，例如 `D:\Tools\MiniMarket`。進入包含 `Setup.bat`、`Start.bat`、`Build_EXE.bat` 與 `mini_market.py` 的根目錄。不要在 ZIP 預覽器內直接執行。

也可使用 [Git for Windows](https://git-scm.com/download/win) 取得 Repository（實際版本以所選 tag 為準）：

```bat
git clone https://github.com/tschiyu/MiniMarket.git
cd MiniMarket
```

雙擊 **`Setup.bat`**（或在專案根目錄 CMD 執行 `Setup.bat`）。工具檢查 Python/Tkinter、建立 `.venv`、檢查 pip 並安裝 `requirements.txt`（pystray、Pillow、websocket-client、tzdata）；必要時重建已確認損壞的虛擬環境。看到 `[OK] Python environment ready.` 即完成。

### 2.4 啟動及打包

- **原始碼執行：** 雙擊 `Start.bat`，使用 `.venv` 中的 pythonw.exe 開啟 App。若要查看錯誤，在 CMD 執行 `.venv\Scripts\python.exe mini_market.py`。
- **打包 EXE：** 先完全結束舊 App，再雙擊 `Build_EXE.bat`。它會自動呼叫 `Setup.bat --build`，安裝打包依賴並產生：

```text
dist/
├── MiniMarket.exe
└── SHA256SUMS.txt
```

直接開啟 `dist\MiniMarket.exe` 即可使用。建議將 EXE 固定在可寫入的資料夾，方便登入啟動及自動更新。下載或打包完成後，在 PowerShell 核對校驗值：

```powershell
Get-FileHash .\MiniMarket.exe -Algorithm SHA256
```

請在 EXE 所在資料夾執行，並比對 `SHA256SUMS.txt`。校驗不是作者簽章；EXE 尚未簽章，只使用可信任來源。

<details>
<summary>手動安裝／打包指令（開發或除錯）</summary>

在專案根目錄 Windows CMD 執行：

```bat
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe mini_market.py
```

要打包時先關閉 App，再執行：

```bat
Setup.bat --build
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name MiniMarket --hidden-import pystray._win32 --collect-all tzdata --icon assets/minimarket.ico --add-data "assets/minimarket.png;assets" mini_market.py
.venv\Scripts\python.exe -c "import hashlib,pathlib; p=pathlib.Path('dist/MiniMarket.exe'); p.with_name('SHA256SUMS.txt').write_text(hashlib.sha256(p.read_bytes()).hexdigest()+'  MiniMarket.exe\n',encoding='ascii')"
```

</details>

### 2.5 首次啟動建議

1. 按「＋股票」建立自選清單；可先使用免 Key 的 Yahoo 行情（可能延遲）。
2. 需要 Fugle 即時台股或期貨行情，先依 [3.8 行情設定與 API Key](#38-行情設定與-api-key) 設定權限及 Key。
3. 選擇「迷你 → 精簡」，直接調整透明度；確認行情更新間隔與 API 額度。
4. 按 `Ctrl+B` 確認公開 Repository 為 `tschiyu/MiniMarket`（或自己的可信任發行 Repository），視需求啟用啟動時檢查更新。

## 3. 完整使用說明

### 3.1 主視窗與操作區

![主視窗編號操作說明](docs/images/v251/main-guide.png)

| 編號 | 功能 | 使用方式 |
| --- | --- | --- |
| ① | 分頁選單 | 切換、增加、改名、排序、刪除與輪播設定 |
| ② | 顯示模式 | 直接選擇迷你／詳細／單檔／跑馬燈，切換快速配置 |
| ③ | 更新行情 | 立即查詢（F5，仍遵守 API 限流） |
| ④ | 視窗置頂 | 點擊開關置頂（Ctrl+T） |
| ⑤ | ＋股票 | 搜尋代號／名稱並加入指定分頁 |
| ⑥ | 設定 | 開啟行情／顯示／工具分類 |
| ⑦ | 自選分頁 | 點擊分頁標籤；右側「＋分頁」新增 |
| ⑧ | 拖曳把手 | 按住商品左側 ⋮⋮ 上下調整順序 |
| ⑨ | 快速刪除 | 滑鼠移入該列顯示 ×；誤刪可 Ctrl+Z |
| ⑩ | 透明度 | 直接拖動滑桿，即時生效並自動保存 |
| ⑪ | 查詢狀態 | 顯示清單及本機查詢時間；點擊進入行情診斷 |

點擊商品可查看詳細報價、來源、時間及錯誤。一般視窗可拖曳標題列移動、拖曳邊框改變大小；過窄時使用水平捲軸。行情「時間」是來源成交時間（台灣時間），與底部本機查詢時間不同。

| 行情欄位／標記 | 意義 |
| --- | --- |
| 價格、漲跌、漲跌幅 | 資料來源提供的行情；預設紅漲綠跌，支援單色 |
| 高 / 低 | 上方最高價、下方最低價，依當日／期貨所選時段 |
| 走勢 | 有效 5 分 K 收盤價，虛線為昨收（如有）；無資料顯示 — |
| `~` | Yahoo 行情，可能延遲或未保證即時 |
| `*` | 保留舊值，或期貨另一時段查詢失敗 |
| `!` / `—` | 行情未取得或錯誤／欄位無資料 |

### 3.2 顯示模式、快速配置與透明度

從目前模式下拉選單直接切換，不必依序循環。`Ctrl+M` 仍可循環切換。

| 模式 | 適用情境 |
| --- | --- |
| 迷你 Mini | 多檔日常看盤、走勢與高低價（見 3.1） |
| 詳細 Full | 完整欄位、較寬走勢圖、來源與時間 |
| 單檔 Single | 只看一檔，按右側 › 換下一檔 |
| 跑馬燈 Ticker | 單行橫向捲動，約 30 px 高 |

**詳細模式** — 查看行情來源及完整欄位。

![詳細模式](docs/images/v251/full.png)

**單檔模式** — 按右側 › 切換股票。

![單檔模式](docs/images/v251/single.png)

**跑馬燈模式** — 不必開設定即可移動、拉伸寬度、調速、調透明度。

![V2.6 跑馬燈直接操作圖解](docs/images/v260/ticker-guide.png)

**快速配置：** 模式 ▾ → 目前模式顯示配置 → 精簡／走勢／完整／預設。精簡只顯示名稱、價格、漲跌幅；走勢加上時間及支援的分時圖；完整顯示該模式全部支援欄位；預設恢復原配置。各模式獨立保存，不會改變股票清單或重新查詢行情。

![精簡配置](docs/images/v251/compact.png)

**透明度：** 一般模式底部、跑馬燈右側都有滑桿。50–100%（100% 完全不透明），拖動立即生效，放開或停止調整約 350 ms 自動保存，不必開設定。四模式共用數值；調整時不查詢行情，拖動期間暫停輪播。滑桿取得焦點時可用方向鍵及 Home/End。

**跑馬燈即時操作（V2.6）：**

| 位置 | 操作 |
| --- | --- |
| ① 左側 ⋮⋮ | 按住拖曳整個視窗，不改變寬度 |
| ② 速度 | 拖動滑桿，或按住「速55」數字左右拖曳；也可在控制項上使用滑鼠滾輪（每次 ±5 px/s）。取得焦點後方向鍵 ±5，Home/End 為最慢／最快 |
| ③ 透明度 | 直接拖曳滑桿（50–100%） |
| ④ 最右側 ↔ | 按住水平拖曳，往右拉寬、往左縮窄；寬度 320–2400 px，受目前 Tk 螢幕寬度限制，高度固定 |
| ≡／右鍵 | 暫停／繼續捲動、切換模式、設定、更新等；Esc 回迷你 |

速度範圍 15–180 px/s（預設 55），寬度與速度立即套用，放開或停止調整約 350 ms 自動保存；重啟、切換模式及切頁均保留。調整期間暫停分頁輪播，但不停止行情與到價通知，不額外刷新行情。暫停文字後改速度不會自動解除暫停。

寬度低於 420 px 時隱藏速度滑桿，直接拖曳速度數字或使用滾輪；分頁按鈕縮為「頁」。拉寬後自動恢復滑桿；560 px 起顯示固定查詢狀態。若需精確輸入數字，仍可從設定 → 顯示 → 跑馬燈寬度 / 速度 → 套用。

### 3.3 搜尋與新增股票

1. 主視窗「＋股票」或 `Ctrl+F`（跑馬燈從右鍵選單進入）。
2. 輸入代號或名稱，例如 `6202`、`台積電`、`0050`、`NVDA`、`Microsoft`、`台指期`、`加權指數`、`費半`；按搜尋或 Enter。
3. 選取搜尋結果，查看價格、漲跌、昨收、最高／最低、成交量、成交值、時間、走勢及行情來源。
4. 選擇底部目標分頁，按「＋ 加到分頁」。同頁不允許同商品重複加入，不同頁可以重複。商品已識別但暫無報價時仍可加入。

![以 6202 搜尋並預覽盛群行情](docs/images/v251/search.png)

搜尋使用 TWSE/TPEx 名錄及 Yahoo 搜尋等來源；成交量保留來源單位，成交值缺漏不推算。搜尋預覽會消耗行情額度。

### 3.4 自選分頁與股票管理

- **新增及切換：** 上方「＋分頁」建立空清單，點分頁標籤或分頁 ▾ 切換。分頁選單可改名、左右移動及確認後刪除；至少保留一頁。最多 12 頁，每頁 30 檔。
- **排序與快速刪除：** 迷你／詳細模式按住左側把手拖曳；移入股票按 × 只刪目前分頁商品，其他頁與通知規則不受影響。順序自動保存。
- **跨頁操作：** 股票右鍵 → 複製至分頁／移動至分頁 → 選目標；不必重新搜尋。
- **批次管理：** `Ctrl+G` → 選來源、目標 → Ctrl 多選／Shift 連續選取 → 複製、移動或刪除。目標有重複商品或超容量時整批拒絕。
- **復原：** 主畫面 `Ctrl+Z` 或「復原刪除」，最多保存本次執行最近 20 次股票刪除；返回原分頁位置。重啟、刪除分頁或完整匯入後相關紀錄不保留；不能復原移動或分頁刪除。

![自選清單管理：來源、目標及批次操作](docs/images/v251/watchlist.png)

<details>
<summary>進階：以文字批次編輯股票</summary>

設定 → 工具 → 進階股票清單編輯；每行 `市場|代號|名稱`，儲存後才生效（操作開啟時的分頁）。

```text
TW|2330|台積電
TW|6488.TWO|環球晶
TW|0050|元大台灣50
TW|^TWII|加權指數
US|NVDA|NVIDIA
US|^IXIC|NASDAQ
US|^SOX|費半
US|^GSPC|S&P 500
US|^DJI|道瓊
FUT|TXF1!|台指期近月
```

</details>

### 3.5 分頁自動輪播

`Ctrl+Shift+R`（或分頁 ▾ → 分頁輪播設定）→ 勾選啟用 → 設定 5–60 秒（預設 15 秒）→ 選全部或指定分頁 → 套用並儲存。

![分頁輪播設定](docs/images/v251/rotation.png)

預設不啟用；至少兩個符合條件的分頁才開始輪播。可勾選滑鼠移入暫停、跳過空分頁（預設勾選）。`Ctrl+R` 快速開關；手動切頁或操作結束重新計時。查詢中、拖曳、設定及選單開啟時等待，實際間隔可能較長。輪播只切換顯示分頁，不停止跨頁通知或文字捲動；切頁可能增加 API 用量。

### 3.6 自訂顯示欄位與個人配置

**欄位設定：** `Ctrl+D` 或設定 → 顯示 → 自訂欄位、字體與列高。各模式勾選所需欄位，再按「套用並儲存」。名稱固定保留。

![四種模式的欄位及字體設定](docs/images/v251/columns.png)

| 可調項目 | 範圍／說明 |
| --- | --- |
| 代號、價格、漲跌金額／幅度、時間 | 四種模式可選 |
| 高低價、走勢、來源 | 迷你、詳細模式可選 |
| 字體及留白 | 8–14 pt、0–8 px（不含跑馬燈） |
| 走勢寬度 | 48–120 px，詳細模式另加 22 px |

**欄位順序與欄寬：** 模式 ▾ → 欄位順序與個人配置（或設定 → 顯示）。選欄位、上移／下移，按「套用順序」。商品名稱固定在首欄；詳細模式相鄰的時間與來源可合併。迷你／詳細模式按住欄名左右拖曳，設定 30–350 px 最小欄寬，保留文字自然寬度；可重設欄寬。

![欄位排序與個人配置](docs/images/v251/layout.png)

**個人配置：** 輸入名稱（1–24 字）→ 保存目前模式欄位、順序、最小欄寬（每模式最多 12 組）→ 從模式 ▾ → 個人配置快速套用。可獨立匯出／匯入 `MiniMarket-layouts.json`；匯入採合併，同名不同內容或超限時拒絕。配置不包含股票、通知、Key、全域字體、透明度及視窗位置；完整設定備份另見 3.11。

### 3.7 到價通知

商品右鍵 → 新增到價通知，或按 `Ctrl+L`。選擇商品，選 ≥ 或 ≤，輸入目標價格（原幣別／指數點數）並按「新增」。

![到價通知管理：台積電大於等於 1100、盛群小於等於 40（示範）](docs/images/v251/alerts.png)

每條規則符合條件的新報價即彈出 App 內通知，觸發一次後停止。最多 30 筆，可同一商品多門檻，支援暫停、重新啟用、刪除、查看觸發紀錄及選用提示音。即使切到其他分頁或縮至系統匣，仍監控所有啟用規則；刪除股票不會刪除規則。

> 通知不是交易下單。新報價時間須晚於規則建立／重新啟用時間、距今不超過 30 分鐘（容許 5 秒時鐘誤差）；舊值、試撮、錯誤或無時間行情不觸發。App 關閉、電腦休眠、離線、限流及延遲行情可能漏報，不能作為唯一交易警示。

### 3.8 行情設定與 API Key

按「設定」或 `Ctrl+,` 開啟設定中心。

![行情設定：更新間隔、額度、串流策略與金鑰](docs/images/v251/settings-market.png)

圖中安全保存及移除金鑰按鈕在 Linux 停用，Windows 正式執行時才提供認證管理員功能。

| 設定 | 使用方式 |
| --- | --- |
| 行情更新間隔 | 預設 30 秒；可選常用數值或輸入 15–600 秒，套用或 Enter |
| Fugle 本機額度 | 預設 60 次／分鐘；依方案選擇或自訂 1–2000 次，並套用 |
| 行情狀態 | Ctrl+I 查看報價時間、來源及失敗原因 |
| 更新策略 | 開啟 REST / WebSocket 設定，見 3.9 |
| Fugle API Key | 申請、測試、套用、永久安全保存或移除 |

**申請與設定 Fugle 金鑰：**

1. 前往 [富果金鑰申請及管理](https://developer.fugle.tw/docs/key/) 或按「申請金鑰 ↗」，登入後申請行情 API Key（非交易 API）。
2. 貼入遮蔽欄位 → 測試連線（直接查台積電 2330，不經 Yahoo 備援）。成功只表示台股查詢成功，不代表期貨或串流權限。
3. 按「安全保存金鑰」永久保存並套用；僅按「套用金鑰」則本次有效。Windows Credential Manager 保存 `MiniMarket/FugleAPIKey`，下次自動讀取；若無已保存值才讀環境變數。
4. 更換金鑰時重新安全保存；按「移除已存金鑰」會清除本次及已存認證，但不撤銷遠端 Key。如果原有環境變數仍在，重啟可能再次讀取。

也可在 CMD 執行 `setx FUGLE_API_KEY "YOUR_API_KEY"`（替換自己的 Key），完全結束 App 再開啟，必要時重新登入 Windows。環境變數不是加密儲存。非 Windows 不支援認證管理員，沒有明文 fallback。

**請勿將 Key 寫入 GitHub、README、Issue、設定備份或共享截圖。** 金鑰不進入 App 一般 JSON、診斷報告及 Log；同一 Windows 使用者權限的其他程式仍可能讀取認證。實際服務額度與權限請查 [Fugle 方案及價格](https://developer.fugle.tw/pricing/)。

### 3.9 即時行情策略、來源與額度診斷

設定 → 行情 → 更新策略（REST / WebSocket）→ 選擇策略、訂閱上限及一般盤外間隔 → 套用。

![REST／Auto／WebSocket 優先設定](docs/images/v251/realtime.png)

| 策略 | 行為 |
| --- | --- |
| REST（預設） | 固定間隔輪詢，逐檔發布，不等整批 K 線完成 |
| Auto | 有 Key 且台股一般盤內建立股票串流，其餘 REST |
| WebSocket 優先 | 同 Auto；關閉盤外節流時亦可嘗試盤外串流，非所有市場強制串流 |

台股股票及 ETF 使用 Fugle Aggregates 串流，單連線、預設 5 訂閱，可調 1–300（以實際方案權限為準）；當前分頁優先選取，超額或未訂閱商品及美股、期貨、指數維持 REST。串流斷線會重連（5–120 秒退避）並使用 REST 備援；有新成交時延長安全 REST 快照間隔至至少 120 秒。舊報價不覆蓋新報價，試撮不作為串流成交。

| 市場 | 行情支援 |
| --- | --- |
| 台股、ETF | Fugle REST／選用 WebSocket；失敗嘗試 Yahoo |
| 台灣加權指數 | Fugle REST／Yahoo |
| 美股、美國指數 | Yahoo REST（非正式公開 API，時效不保證） |
| 台指期近月 `TXF1!` | Fugle REST 日／夜盤，需期權行情權限；無 Key 不顯示虛構價格 |

一般盤外節流預設開啟，間隔 300 秒（60–600 秒，不短於正常間隔）。一般交易時間：台股 09:00–13:30、台指期日盤 08:45–13:45、夜盤 15:00–次日 05:00（週五跨週六）；美股 09:30–16:00 美東時間，自動處理 DST。僅一般時段估算，**未納入正式假日日曆、特殊休市、結算提前收盤、美股盤前盤後**。F5 仍受限流保護。

**行情狀態（Ctrl+I）**

![行情狀態與 API 額度](docs/images/v251/market-status.png)

查看最近 60 秒 Fugle 用量、來源冷卻、訂閱目標、每檔資料距今時間及下次 REST 排程。診斷本身不查詢行情。本機計數含報價、K 線、搜尋、測試、重試；相同並行請求共用及快取命中不重複計數。不包含其他 App 或重啟前用量。HTTP 429 依 Retry-After 冷卻，無指示預設 60 秒；暫時性錯誤有限重試，舊值標記保留。

免費基本方案的設定基準：REST 60 次／分鐘、串流 5 訂閱（請以實際方案為準），30 秒輪詢、一般盤外 300 秒。精簡／跑馬燈／系統匣及純跨頁通知不查不必要的 Fugle K 線；需要走勢再切回（必要時 F5），Yahoo 則沿用單一 Chart API。資料距今時間不等於傳輸延遲，查詢頻率不等於行情即時性。

### 3.10 設定中心與 Windows 常駐

設定中心分成三類：

| 分類 | 功能 |
| --- | --- |
| 行情 | 更新間隔、API 額度、策略及 Key（見 3.8–3.9） |
| 顯示 | 顯示模式、精簡配置、置頂、單色、跑馬燈寬度／速度、欄位與個人配置 |
| 工具 | 到價通知、分頁輪播、Windows 常駐、備份／版本更新、自選清單管理、效能診斷、進階股票清單編輯 |

<p>
<img src="docs/images/v251/settings-display.png" width="430" alt="顯示設定" />
<img src="docs/images/v251/settings-tools.png" width="430" alt="工具設定" />
</p>

常用選項立即保存；跑馬燈直接拖曳寬度與速度也自動保存。設定中心的精確數值輸入、金鑰、進階設定及匯入等需確認或按套用。

**Windows 常駐：** 設定 → 工具 → Windows 常駐，勾選所需功能再套用。預設最小化至系統匣開啟、按 X 至系統匣與登入啟動關閉。

![Windows 常駐設定（Linux 示範，Windows 專用控制項停用）](docs/images/v251/desktop.png)

- 最小化或 `Ctrl+H` 縮至系統匣（Windows）；跑馬燈從 ≡／右鍵進入。點工作列右下角 `^` 找圖示，左鍵恢復，右鍵可更新、通知管理、設定、結束。
- 隱藏主視窗後行情與到價通知持續，GUI、跑馬燈及分頁輪播暫停。系統匣選「結束 Mini Market」才停止 App；睡眠及登出不提供監控。
- 啟用登入自動啟動後，可選登入時直接縮至系統匣。以目前使用者的 Windows Run Key 登錄，不需管理員權限；搬移 EXE 後重新套用，移除 App 前取消。
- 重複手動啟動會喚回原有視窗（同一 Windows 登入工作階段）；不是開第二個 App。PyInstaller 父／子程序不代表重複執行。

### 3.11 設定備份、效能診斷與報告

**設定備份：** `Ctrl+B` → 匯出／匯入設定。完整 JSON 包含自選分頁、欄位、通知、配置與常駐偏好；不含 Fugle Key、Windows Run 登錄或行情快取。匯入會取代現有設定，非合併；先關閉其他子視窗並確認，App 另保留匯入前備份。

**效能診斷：** `Ctrl+P` 或設定 → 工具 → 效能診斷。

![效能診斷畫面：本機 CPU/RAM 及模擬請求統計](docs/images/v251/performance.png)

| 指標 | 解讀 |
| --- | --- |
| CPU / RAM | 每 5 秒取樣；CPU 單核心為 100%，RAM 為目前 GUI 程序 Working Set / RSS，非整個 EXE 程序樹 |
| 歷史與峰值 | 最近 120 點（正常約 10 分鐘）、本次取樣峰值，關閉診斷仍取樣 |
| REST | 累計實際網路嘗試、成功、失敗、共用、阻擋；各來源最近 256 筆平均／P95 延遲 |
| WS / GUI | 串流連線及重連、行情事件、清單重建、局部更新及略過重繪 |
| 佇列 / 額度 | REST / WS 待處理訊息及 Fugle 最近 60 秒用量 |

按「匯出診斷報告」儲存 `MiniMarket-diagnostics.json`。僅含白名單數值及版本等資訊，**不含金鑰、股票代號／價格、設定、私人路徑、URL 或原始 Log**，不自動上傳。可提供給維護者排查常駐卡頓、連線及記憶體問題。詳見 [效能量測與長時間驗收](docs/PERFORMANCE.md)；目前未完成 Windows 8–24 小時長跑，不宣稱 CPU/RAM 改善比例。

### 3.12 快捷鍵速查

App 取得鍵盤焦點時有效，並非 Windows 全域快捷鍵。

| 快捷鍵 | 功能 | 快捷鍵 | 功能 |
| --- | --- | --- | --- |
| F5 | 立即更新 | Ctrl+F | 搜尋股票 |
| Ctrl+M | 循環切換模式 | Ctrl+T | 置頂開關 |
| Ctrl+D | 自訂欄位 | Ctrl+, | 設定中心 |
| Ctrl+G | 清單管理 | Ctrl+Z | 復原刪除 |
| Ctrl+Tab | 下一頁 | Ctrl+Shift+Tab | 上一頁 |
| Ctrl+R | 輪播開關 | Ctrl+Shift+R | 輪播設定 |
| Ctrl+L | 到價通知 | Ctrl+H | 縮至系統匣（Windows） |
| Ctrl+I | 行情狀態 | Ctrl+P | 效能診斷 |
| Ctrl+B | 備份與更新 | Esc | 跑馬燈回迷你 |

## 4. GitHub 版本更新與維護

### 4.1 App 內檢查與安裝更新

![V2.6 備份與版本管理](docs/images/v260/update.png)

1. `Ctrl+B` → Repository 填入 `tschiyu/MiniMarket`（owner/repository，不是完整 URL；可改用可信任公開發行 Repository）。
2. 如需要，勾選「啟動時自動檢查更新」，按「儲存更新設定」（預設關閉，每次啟動查詢一次）。
3. 點「檢查更新」；發現正式新版後確認版本、來源及附件，再同意安裝。下載、驗證、替換、重啟會自動處理。原始碼模式只提供 Release 連結，不覆寫 Git 工作區。
4. Ctrl+B 查看最近更新結果。失敗的同一 Repository／版本不再於啟動時重複提示，可手動重試。

**更新條件：** 公開 Repository、正式 Release（非 Draft / Pre-release）、更新版本、原名 `MiniMarket.exe`（Windows x64 單檔 ≤250 MiB）、`SHA256SUMS.txt`、EXE 目錄可寫入。SHA-256 為完整性校驗，不是簽章。大小寫 v/V tag 均可辨識。只有 Source code.zip/tar.gz 無法自動安裝。

```mermaid
flowchart LR
    A[檢查 Release] --> B[使用者確認]
    B --> C[下載並校驗]
    C --> D[備份 EXE 與設定]
    D --> E[啟動新版]
    E --> F{90 秒內健康確認}
    F -->|成功| G[完成更新]
    F -->|失敗| H[嘗試回滾並重啟舊版]
```

V2.4 及以上的更新工具使用 protocol 1、Job Object、更新 Mutex；健康確認涵蓋版本、token、GUI 與設定寫入，不以行情連線成功為門檻。從 V2.5.1 → V2.6.0 保留同一協定；舊於 V2.4 的已安裝 EXE 仍使用舊 updater。健康確認後崩潰、斷電或復原失敗可能需手動處理。更新期間暫停行情與通知。[完整更新架構及手動復原](docs/UPDATE_ARCHITECTURE.md)。

### 4.2 維護者發布新版本

已有 Repository：先 clone／更新 main，將新版專案檔案複製到根目錄，保留 `.git`，確認 `.github/workflows/ci.yml` 一併上傳。初次建立時先建立空 Repository，再 `git init`、設定 origin 及 main；提交前檢查無金鑰或私人設定。

```bash
git add .
git diff --cached --stat
git commit -m "v2.6.0: Add live ticker resizing and speed controls"
git push origin main
```

Actions 將執行 Linux 回歸測試、Windows 原生測試、PyInstaller 打包及 EXE 健康 smoke test，成功後上傳 `MiniMarket-Windows-x64` artifact。先實機驗收，再建立版本 tag：

```bash
git tag -a v2.6.0 -m "Mini Market V2.6"
git push origin v2.6.0
```

正式 tag 的 Workflow 成功後建立 Draft Release；維護者核對後才按 Publish release。

| Release 欄位 | 填寫內容 |
| --- | --- |
| Tag | `v2.6.0` |
| Title | Mini Market V2.6 |
| Description | [RELEASE_NOTES.md](RELEASE_NOTES.md)（CI 自動填入，可審核） |
| Assets | `MiniMarket.exe`、`SHA256SUMS.txt`（同一版本的 Build 產物） |
| Latest release | 驗收通過後正式發布，設為 latest，不勾 pre-release |

若 Actions 未建立草稿，可由成功的 tag build 下載兩個附件，手動建立 Release。只推送原始碼或 tag 不會觸發 App 更新；不要重寫已發布 tag 或把舊 EXE 改名當作新版。Private Repository 無法匿名更新，可另建公開發行 Repository（需先審查授權）。

## 5. 資料保存與故障排除

個人資料保存在 `%LOCALAPPDATA%\MiniMarket\`，與 Repository 和 `.venv` 分開。

| 檔案 | 用途 |
| --- | --- |
| `settings.json` | 自選分頁、顯示、輪播、通知及更新偏好 |
| `settings.json.bak` | 上一份有效設定，自動復原使用 |
| `settings.json.preimport` | 匯入前設定備份 |
| `settings.json.corrupt-*` | 損壞設定留存 |
| `minimarket.log` | 循環診斷 Log（256 KiB／檔、最多 2 份輪替備份） |
| `update-result.json` | 最近更新結果 |
| 安裝目錄 `MiniMarket.exe.bak` | 上一版 EXE；更新交易資料夾另保存設定快照 |

| 問題 | 處理方式 |
| --- | --- |
| Start 無法啟動 | 重跑 Setup.bat；用 `.venv\Scripts\python.exe mini_market.py` 查看錯誤 |
| `pip._vendor.rich` 缺失 | pip 損壞；重跑 Setup.bat。若仍失敗，確認 `.venv` 僅為可重建虛擬環境後刪除，再執行 Setup；勿單獨安裝 rich 修復 |
| Fugle 401／403／429 | 檢查 Key／權限／額度，Ctrl+I 查看原因；延長間隔、精簡欄位，勿頻繁 F5 |
| 沒有台指期或走勢 | 確認相應行情權限、額度與時段；走勢恢復後等下一輪或 F5 |
| 股價與券商不同 | 確認來源、行情時間及交易時段，Yahoo 可能延遲 |
| 找不到股票 | 確認代號／名稱、TW/TWO 後綴、來源連線 |
| 系統匣找不到視窗 | 展開工作列 ^ 或再次啟動 App；確認 Windows 依賴及設定 |
| 更新失敗／缺少附件 | 確認公開正式 Release、EXE 與 SHA256；原始碼模式需自行 Build |
| Actions 無流程 | 確認遠端 main 有 `.github/workflows/ci.yml`，未漏傳隱藏資料夾 |
| 設定異常／新版崩潰 | 先退出 App、備份現況；依 [更新復原文件](docs/UPDATE_ARCHITECTURE.md) 核對版本與快照後復原 |
| Windows 安全提示 | 核對可信來源、校驗及公司政策；勿關閉安全防護強制安裝 |

## 6. 開發、驗收與參考資料

| 檔案／模組 | 用途 |
| --- | --- |
| `mini_market.py` | Tkinter GUI、股票與通知、行情協調 |
| `market_policy.py` / `realtime.py` | REST 額度、冷卻、串流與一般交易時段 |
| `performance.py` | CPU/RAM、請求合併、效能統計及診斷 |
| `maintenance.py` / `updater.py` / `update_health.py` | 版本、備份、更新交易與健康確認 |
| `windows_integration.py` / `credential_store.py` | 系統匣、登入啟動、Mutex、金鑰保存 |
| `Setup.bat` / `Start.bat` / `Build_EXE.bat` | 架設、啟動與打包 |
| `.github/workflows/ci.yml` / `tests/` | CI、測試、EXE smoke test |
| `docs/images/v251/` | 本版實際操作截圖及編號圖解 |

在專案根目錄 Windows CMD（完成 Setup 後）執行：

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Linux 無桌面測試環境（需 Tkinter、Xvfb、xauth）：

```bash
xvfb-run -a -s '-screen 0 1280x1024x24' python -m unittest discover -s tests -v
```

**驗證狀態：** V2.6 新增跑馬燈直接操作測試，包含滑鼠拖曳、速度即時套用、欄位自適應、350 ms 合併寫入及重啟保留。Linux/Xvfb（Python 3.13.5）逐模組獨立執行 183 項測試：180 通過、3 項 Windows 專用跳過。 Windows 原生 GUI／高 DPI／多螢幕、正式行情、端對端更新及長時間常駐仍待驗收。參閱 [Windows 發布前驗收清單](docs/ACCEPTANCE.md)。

專項文件： [版本紀錄](CHANGELOG.md) · [本版 Release Note](RELEASE_NOTES.md) · [效能量測](docs/PERFORMANCE.md) · [更新架構](docs/UPDATE_ARCHITECTURE.md) · [後續 Roadmap](docs/ROADMAP.md) · [貢獻規範](CONTRIBUTING.md)。

外部參考：[Fugle REST](https://developer.fugle.tw/docs/data/http-api/intraday/quote/) · [Fugle WebSocket](https://developer.fugle.tw/docs/data/websocket-api/getting-started/) · [Fugle 期貨](https://developer.fugle.tw/docs/data-futopt/http-api/intraday/quote/) · [Yahoo 行情延遲](https://help.yahoo.com/kb/finance/article-exchanges-data-delays-sln2310.html) · [TWSE](https://www.twse.com.tw/) · [TAIFEX](https://www.taifex.com.tw/) · [NYSE](https://www.nyse.com/trade/hours-calendars) · [GitHub Releases API](https://docs.github.com/en/rest/releases/releases#get-the-latest-release)。

> 本專案目前尚未指定開源授權，發布前需確認程式碼、pystray、Pillow、websocket-client、tzdata 等第三方授權與行情商條款。僅供行情觀察，不保證資料即時、完整或正確，不取代券商交易或風控系統。遵守工作場所軟體及資訊安全政策。
