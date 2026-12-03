# Mini Market

![Version](https://img.shields.io/badge/version-1.0.0-blue) ![Platform](https://img.shields.io/badge/platform-Windows-0078D4) ![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)

**Windows 桌面迷你看盤工具｜台股、美股、台指期、大盤指數**

以 Python / Tkinter 實作的小型桌面行情工具，支援置頂、透明度、單行跑馬燈、自選多分頁與股票搜尋。在不佔用大量桌面空間的情況下觀察行情，不提供交易下單。

目前版本：**v1.0.0（正式穩定版候選）**。以 v0.9 為基礎，保留全部看盤及 Windows 常駐功能，新增行情恢復、設定備份與復原、手動版本檢查、診斷紀錄及 App Icon。Windows 實機與正式行情驗收完成後才建議發布為正式穩定版。

## 目錄

- [功能總覽](#功能總覽)
- [快速啟動與 EXE](#快速啟動與-exe)
- [使用手冊](#使用手冊)
- [行情來源與限制](#行情來源與限制)
- [設定與資料安全](#設定與資料安全)
- [專案結構](#專案結構)
- [測試與驗證](#測試與驗證)
- [GitHub 維護與發布](#github-維護與發布)
- [常見問題](#常見問題)
- [授權與注意事項](#授權與注意事項)

## 功能總覽

| 功能 | 說明 |
| --- | --- |
| 四種顯示模式 | 迷你、單檔、詳細、單行橫向跑馬燈 |
| 台股、美股、台指期、大盤 | Yahoo / Fugle 行情；期貨需要 Fugle 權限 |
| 股票搜尋 | 支援代號及名稱，預覽報價後指定分頁加入 |
| 多分頁 | 最多 12 頁，每頁 0–30 檔，自訂名稱與順序 |
| 分頁自動輪播 | 5–60 秒、指定分頁、滑鼠移入暫停、跳過空頁；預設關閉 |
| 快速管理 | 滑鼠移入顯示 ×；拖曳左側把手排序 |
| 高 / 低與迷你走勢 | 迷你、詳細模式與搜尋預覽；5 分 K 收盤價、昨收參考線 |
| 行情時間 | 顯示個別來源時間，與本機查詢時間分開 |
| 視窗設定 | 置頂、透明度、單色、保存位置及大小 |
| 自動查詢 | 預設 30 秒，完成一輪後再計時，輪詢目前頁及啟用的到價規則 |
| 到價通知 | ≥ / ≤ 條件、一次性彈窗、選用提示音、暫停、重新啟用與觸發紀錄 |
| 自訂顯示欄位 | 四種模式各自勾選欄位；清單字體、列上下留白與走勢寬度 |
| Windows 系統匣 | 左鍵恢復、右鍵操作、縮至系統匣持續監控 |
| 登入啟動 / 單一執行個體 | 需手動啟用登入啟動；同一 Windows 登入工作階段只允許一個 v0.9 以上 App |
| 資料保存 | 自選清單及設定留在本機；API Key 不寫入設定檔 |
| 穩定性 | 暫時性連線錯誤有限重試、整批失敗退避、拒絕較舊報價覆蓋 |
| 維護工具 | 設定匯入／匯出、自動備份、手動 GitHub Release 檢查、循環診斷 log |

### 實際介面（模擬行情）

以下為保留的 Linux / Xvfb v0.6 基礎介面截圖，價格為測試資料，並非即時行情。Windows 字體、DPI 及邊框可能不同。

![Mini 模式：高低價與分時走勢](docs/images/mini-v06.png)

![股票搜尋與分時預覽](docs/images/search-v06.png)

### 四種模式

| 模式 | 用途 |
| --- | --- |
| Mini | 多檔股票直向排列，含高低價、迷你走勢、拖曳及快速刪除 |
| Single | 顯示單檔商品，可切換下一檔 |
| Full | 詳細清單與行情來源、時間、高低價及較寬走勢圖 |
| Ticker | 約 30 px 高的橫向捲動列，可切換分頁 |

跑馬燈文字示意（非即時行情）：

```text
⋮⋮ 台股 ▾ │ 2330 1085 +1.40% 13:31 │ 6202 43.55 +3.20% 13:30 │ ≡
```

## 快速啟動與 EXE

### 方法 A：執行原始碼

1. 安裝 [Python 3.10 以上（Windows）](https://www.python.org/downloads/windows/)，建議使用 Python 3.12 x64，保留 Tcl/Tk 選項。
2. 下載或 clone Repository，解壓縮至任意資料夾。
3. 首次於專案根目錄執行 `py -3 -m pip install -r requirements.txt`（Windows 系統匣需要 pystray、Pillow）。若使用既有 `.venv`，請使用 `.venv\Scripts\python.exe -m pip install -r requirements.txt`。
4. 雙擊 `Start.bat`；若存在 `.venv`，優先使用該環境。缺少系統匣依賴時仍可開啟一般視窗，但不可縮至系統匣。

也可以在命令列啟動，方便查看錯誤：

```bat
py -3 mini_market.py
```

### 方法 B：本機打包 EXE

雙擊 `Build_EXE.bat`。工具會建立 `.venv`、安裝 `requirements-build.txt` 中的 Windows 執行依賴及固定版本的 PyInstaller，再產生 `dist\MiniMarket.exe`。需要網路及安裝 Python 套件的權限。

手動打包（Windows CMD）：

```bat
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name MiniMarket --hidden-import pystray._win32 --icon assets/minimarket.ico --add-data "assets/minimarket.png;assets" mini_market.py
```

### 方法 C：GitHub Actions / Releases

將專案推到 GitHub 後，CI 成功時可至 **Actions → Test and build Windows EXE → 成功的執行紀錄 → Artifacts → MiniMarket-Windows-x64** 下載 EXE 與 SHA-256 校驗檔。若維護者已手動發布 Release，也可由 Releases 下載。

本專案 ZIP 是原始碼，不內含已編譯的 EXE。EXE 是 Windows x64 單檔打包產物，執行時不需另外安裝 Python；尚未在 Windows 實機驗證。

## 使用手冊

### 快捷鍵

以下快捷鍵需 App 取得鍵盤焦點，並非全域快捷鍵。

| 快捷鍵 | 功能 |
| --- | --- |
| `Ctrl+H` | 縮至 Windows 系統匣（App 取得焦點時） |
| `Ctrl+M` | 切換四種顯示模式 |
| `Ctrl+T` | 開關置頂 |
| `Ctrl+F` | 搜尋股票 |
| `Ctrl+,` | 設定 |
| `Ctrl+L` | 到價通知管理 |
| `Ctrl+D` | 自訂顯示欄位 |
| `Ctrl+R` | 啟用／停止分頁輪播 |
| `Ctrl+Shift+R` | 開啟分頁輪播設定 |
| `Ctrl+Tab` | 下一分頁 |
| `Ctrl+Shift+Tab` | 上一分頁 |
| `F5` | 立即更新 |
| `Esc` | 跑馬燈回到迷你模式 |

### 基本操作

- 模式按鈕 / Ctrl+M：迷你 → 單檔 → 詳細 → 單行橫向跑馬燈 → 迷你。
- 單檔模式 ›：切換商品。點擊任何報價列：查看來源、時間、錯誤。
- 置頂 / Ctrl+T：開關視窗置頂。F5：立即重新查詢。
- 設定 / Ctrl+,：自選清單、查詢間隔、透明度、單色、Fugle key。
- 一般模式可拖曳標題列移動視窗，使用系統視窗邊框調整尺寸。
- 跑馬燈模式請使用左側 ⋮⋮ 拖曳把手移動，右側 ≡ 或滑鼠右鍵開啟選單。
- 設定保存於 %LOCALAPPDATA%\MiniMarket\settings.json。
- API Key 不寫入設定檔。可由環境變數 FUGLE_API_KEY 提供，或每次於設定輸入。

### Windows 系統匣與登入啟動（v0.9）

一般模式點「縮至匣」、按最小化按鈕，或在 App 取得焦點時按 `Ctrl+H`。跑馬燈從右鍵／≡ 選單選「最小化至系統匣」。Windows 工作列右側若沒有顯示圖示，先展開 `^` 通知區域。左鍵點 Mini Market 圖示恢復視窗；右鍵開啟功能選單：

- 顯示主視窗、最小化至系統匣、立即更新行情、到價通知管理、Windows 常駐設定、結束 Mini Market。
- 縮至系統匣不停止程式；背景輪詢目前分頁及所有已啟用通知規則，仍會顯示到價彈窗（非 Windows Toast）。為減少畫面更新，暫停分頁輪播與跑馬燈動畫，恢復視窗時重新計時。
- 有編輯／子視窗開啟時不縮至匣，避免操作中斷。系統匣建立失敗時保留可用主視窗，重新啟動亦可要求原視窗恢復。
- 在系統匣選「結束 Mini Market」才會真正結束常駐模式；原有進行中的網路查詢可能尚需完成或逾時後才完全退出。睡眠、關機、登出、無網路或資料延遲仍會影響通知。

進入「設定 → Windows 常駐設定」，或使用系統匣右鍵選單。

![Windows 常駐設定（Linux 虛擬桌面、模擬系統匣及登錄狀態）](docs/images/desktop-v09.png)

此截圖為實際 Tk 設定視窗，但系統匣與登錄狀態使用模擬介面，非 Windows 實機驗證。

| 設定項目 | 新安裝 / 升級預設 | 說明 |
| --- | --- | --- |
| 按最小化時縮至系統匣 | 開啟 | 關閉則使用一般 Windows 最小化 |
| 按視窗 X 時縮至系統匣 | 關閉 | 預設 X 仍會真正結束 App |
| 登入 Windows 時自動啟動 | 關閉（沒有登錄項目時） | 明確勾選並套用才註冊 |
| 登入自動啟動時直接縮至系統匣 | 關閉 | 僅登入啟動帶有 `--startup` 參數時生效；手動開啟仍顯示主視窗 |
| 單一執行個體 | 固定啟用 | 同一 Windows 登入工作階段，v0.9 以上共用同一名稱 |

登入啟動使用目前使用者的標準 `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run`，值名稱 `MiniMarket`，不需要系統管理員權限，不安裝服務或排程。EXE 模式記錄 EXE 絕對路徑，原始碼模式記錄 Python 解譯器及 `mini_market.py` 絕對路徑，含 `--startup`；含空格路徑會正確加引號，總指令限 260 字元。搬移程式、重建虛擬環境或移除 App 前，請先取消登入啟動，或重新套用新路徑。Windows「設定 → 應用程式 → 啟動」或工作管理員的啟動應用程式可另外停用，App 不會繞過該設定。這是使用者登入後執行，不是在未登入時提供服務。只有原本以使用者環境變數持久保存的 Fugle API Key 才可能在登入啟動時可用；GUI 單次輸入或僅命令列 session 設定不會保留。

單一執行個體由 Win32 命名 Mutex 和自動重設 Event 實現，重複手動啟動不建立新 Tk 視窗，也不另行查詢行情；而是要求原視窗恢復。重複登入自動啟動則直接結束新個體。關閉後 Windows 釋放 handle，無需刪除鎖定檔。v0.8 或更早版本沒有此限制，升級前先結束舊版。PyInstaller onefile 本身可能有父／子程序，這不等於兩個 App 執行個體。Windows 以外仍可執行原本 GUI 測試，不提供 Windows 特有常駐功能。

參考：[pystray Windows 使用說明](https://pystray.readthedocs.io/en/latest/usage.html)、[Microsoft Run / RunOnce](https://learn.microsoft.com/en-us/windows/win32/setupapi/run-and-runonce-registry-keys)。

### 單行橫向跑馬燈

- 無標題列，約 30 px 高（依 DPI 調整），預設 760 px 寬。
- 自選清單由右至左連續循環，預設呈現名稱、價格、漲跌幅及行情時間；可自訂欄位。
- 設定可調整寬度 320~2400 px（受螢幕寬度限制）、速度 15~180 px/s（預設 55）。
- 右鍵或 ≡ 選單：暫停/繼續捲動、啟用/停止分頁輪播、輪播設定、立即更新、置頂、切換模式、到價通知、顯示欄位、設定、結束。
- 暫停捲動只停止文字移動，不停止行情查詢或分頁輪播；停止分頁輪播也不會停止文字捲動。更新資料時保留捲動偏移，切頁時重新從該頁起點開始。
- 點擊商品文字查看行情時間、來源及錯誤；右側「查」表示本機查詢時間。
- ~ 表示 Yahoo 報價（可能延遲），* 表示保留舊值或期貨另一時段查詢失敗，! 表示未取得報價或有查詢錯誤。
- 跑馬燈支援既有透明度及單色設定，記憶位置、寬度、速度、模式。
- Esc 可於跑馬燈視窗具有鍵盤焦點時回到迷你模式；選單也可切換。
- 不修改 Windows 工作列或監控設定，不需管理員權限執行原始碼。

### 股票搜尋與預覽

- 一般模式按「＋」或 Ctrl+F；跑馬燈右鍵 / ≡ → 新增股票 / 搜尋。
- 輸入代號或名稱，按搜尋或 Enter，例如 6202、盛群、6488、0050、NVDA、Microsoft、台指期、加權指數、費半。
- 選擇搜尋結果，預覽價格、漲跌、昨收、最高、最低、成交量、成交值及行情時間（台灣時間）。
- 按「＋ 加到分頁」直接保存，可用下拉選單指定目標分頁；同分頁防止同市場同代號重複（含 .TW/.TWO），不同分頁允許相同商品。
- 設定內也可搜尋；從設定加入時須按「儲存並更新」才生效。
- 台股名錄使用 TWSE / TPEx 每日收盤資料的代號及名稱（不是即時報價），成功查詢後記憶體快取一小時。
- 美股及其他名稱使用 Yahoo 非正式搜尋 API；若代號未找到，可嘗試 chart 行情驗證。常見指數及台指期近月有內建別名。
- 行情預覽沿用 Fugle/Yahoo；缺少欄位顯示 —，不推算成交值。成交量保留來源單位，未統一換算股數。
- 若已識別商品但行情暫時失敗，仍可加入，並在自選清單標示錯誤。搜尋失敗會顯示提示。
- v0.4 新增多分頁功能，見下節。

### 多分頁自選清單

- 迷你 / 詳細模式：上方分頁列可直接切換，右側 ＋ 建立分頁；分頁名稱可自訂。
- 所有模式：左側目前分頁 ▾ 開啟管理選單，可切換、增加、改名、左右調整順序、刪除（須確認）。
- 跑馬燈：左側分頁下拉選單，或右鍵 / ≡ → 自選分頁；保持單行高度。
- Ctrl+Tab / Ctrl+Shift+Tab：下一個 / 上一個分頁（App 取得焦點時）。
- 最多 12 個分頁，每頁 0~30 檔；至少保留一頁。新分頁預設為空並切換至該頁。
- 搜尋視窗預設選擇開啟時的分頁，下拉可改為其他分頁；不會強制切換目前顯示分頁。
- 設定視窗編輯開啟時的分頁；從該設定視窗開啟搜尋時，加入暫存清單，須儲存才生效。
- 輪詢目前分頁及所有啟用的到價規則（按市場及代號去重），切換後立即發出更新請求；如果前一輪尚未完成，會在完成後更新新頁。
- 舊版單一清單自動轉入「分頁 1」，保留原有設定；保存分頁名稱、順序、內容及目前分頁。
- 建議更新前備份 settings.json；v0.3 不支援多分頁，請避免使用舊版本覆寫新版設定。

### 分頁自動輪播（v0.8）

1. 點左上角目前分頁 `▾` →「分頁輪播設定…」，或按 `Ctrl+Shift+R`。跑馬燈右鍵 / ≡ 選單及一般設定亦可進入。
2. 勾選「啟用自動輪播」，設定輪播間隔；選擇所有分頁，或取消勾選「所有分頁」後指定參與的分頁。
3. 視需求保留滑鼠移入暫停、跳過空分頁，按「套用並儲存」。分頁按鈕前出現 `↻` 代表已啟用（可能正處於暫停或不足兩個分頁的待機狀態）。
4. 可隨時從分頁選單或 `Ctrl+R` 停止／重新啟用。手動切換分頁仍有效，並重置輪播計時。

![分頁輪播設定（模擬清單，Linux / Xvfb）](docs/images/rotation-v08.png)

| 設定 | 預設 | 說明 |
| --- | --- | --- |
| 啟用輪播 | 否 | 升級後不改變既有操作；保存設定後重開 App 可自動恢復 |
| 輪播間隔 | 15 秒 | 5–60 秒整數，為切頁目標間隔，非行情更新頻率 |
| 所有分頁 | 是 | 新增分頁自動參與；指定模式以分頁 ID 保存勾選狀態 |
| 滑鼠移入暫停 | 是 | 移入主視窗（包含子控制項）暫停，離開後重新等待完整間隔 |
| 跳過空分頁 | 是 | 不輪播沒有商品的分頁；可關閉 |

- 迷你、詳細、單檔、跑馬燈模式均使用相同輪播設定；單檔仍顯示該頁第一檔商品，跑馬燈維持單行並從新分頁起點開始捲動。
- 順序依分頁列目前的排列，由最後一個符合條件的分頁回到第一個。重新命名不影響選取；刪除分頁會移除對應 ID。少於兩個符合條件的分頁時待機，不強制切換或反覆查詢。
- 手動切換（包含重新選取目前分頁）及切換顯示模式會重置輪播計時；若手動進入未參與的分頁，下一次輪播從其後方最近的符合條件分頁繼續。
- 拖曳商品、拖曳跑馬燈位置、開啟選單、搜尋、設定、到價通知等子視窗期間暫停；操作完畢重新等待完整間隔，不會補播錯過的分頁。滑鼠移入暫停可關閉，但上述互動保護仍保留。
- 輪播使用獨立 Tk 計時器，不阻塞 GUI。若輪播時間已到、行情仍在查詢，等待查詢完成再切換，實際間隔可能長於設定；避免切換世代導致正在取得的報價被丟棄。切換後沿用既有立即查詢機制，仍只查目前頁及所有啟用的到價規則。輪播越快可能產生越多 API 請求，建議 15–30 秒，並遵守來源限流。
- 暫停／停止輪播不停止行情更新、到價通知或跑馬燈文字捲動。關閉 App 後不執行；設定與目前分頁會保存。

### 自選清單快速操作

- 迷你 / 詳細模式：每檔股票新增或保留獨立行情時間欄；當日 HH:MM，非當日 MM/DD HH:MM，詳細模式含秒及來源。
- 時間為來源提供的行情時間（台灣時間），無時間顯示 —；底部查詢時間與行情時間不同。
- 滑鼠移入某一列，該列反白且右側顯示 ×。直接點擊即刪除目前分頁內的商品，不影響其他分頁，不另跳確認視窗。
- 按住左側 ⋮⋮ 上下拖曳，放開後保存新順序；靠近清單邊緣移動滑鼠可捲動清單。更新行情不打斷拖曳。
- 排序立即套用於同分頁的跑馬燈與單檔模式；切換分頁、重開程式皆保留順序。
- 單檔與跑馬燈亦顯示個別行情時間；請切到迷你或詳細模式進行拖曳及刪除。
- 跑馬燈左側 ⋮⋮ 仍用來移動整個視窗，不是商品排序。

### 高低價與分時迷你走勢（v0.6）

- 「高 / 低」欄上方為來源報價的最高價、下方為最低價；一般交易時段或所選期貨日／夜盤的統計，並非 52 週高低價，也非漲跌停價。
- 「走勢」欄使用 5 分 K 的收盤價與實際時間排序，僅繪製有效資料點，時間軸為已取得的首末 K 線時間；不填補缺漏，不是逐筆成交走勢，不合併不同期貨交易時段。
- 紅線：最後一根 K 線收盤高於昨收；綠線：低於昨收；單色設定、平盤或無昨收時使用中性色。虛線為昨收參考線（來源有提供時）。線色依最後 K 線而非最新一筆報價，兩者可能不同。
- 只有一個有效 K 線點時以圓點呈現；無分時資料時顯示 —，缺高低價也顯示 —，不從收盤點猜測高低價。
- Yahoo 沿用既有 `range=1d&interval=5m` 查詢內的資料，無額外分時請求；Fugle 使用同一商品與時段的 `intraday/candles`，每份有效回應快取 60 秒（記憶體、按商品／日期／時段／實際合約區隔）。報價查詢間隔仍依設定，分時資料可能慢於報價。
- Fugle K 線日期及商品須與報價匹配，夜盤跨午夜保留夜盤開盤日期，不接到日盤。K 線查詢失敗不影響成功取得的價格或高低價，點擊報價列可查看分時狀態與最後 K 線時間。
- 迷你模式預設 520 px、最小 320 px；詳細模式預設 850 px、最小 350 px。內容超出寬度時出現水平捲軸。單檔及跑馬燈不顯示走勢及高低價，點擊商品可查看詳細資料。
- 搜尋結果新增迷你走勢與分時狀態；同一分頁重複加入、拖曳排序、快速刪除規則不變。

### 到價通知（v0.7）

1. 在迷你、詳細或單檔模式的商品列按右鍵 → 新增到價通知；也可從設定、跑馬燈右鍵選單或 `Ctrl+L` 開啟通知管理。
2. 從所有自選分頁選擇商品，指定「大於等於 ≥」或「小於等於 ≤」，輸入目標價格（商品原幣別或指數點數），按新增。
3. 取得符合條件的新報價時，App 彈出非模態通知視窗，包含商品、門檻、實際報價、行情時間、來源。可選擇提示音（預設關閉）。清單中 ◇ 代表有啟用的通知規則。
4. 每個規則觸發一次即停止監控，可於管理頁查看最後觸發價及行情時間、暫停、重新啟用或刪除。重新啟用會清除該筆舊觸發紀錄並重新等待新報價；欲修改門檻可刪除再新增。

![到價通知管理](docs/images/alerts-v07.png)

| 項目 | 行為 |
| --- | --- |
| 規則上限 | 30 筆，允許同一商品設定多個門檻 |
| 監控範圍 | 目前分頁 + 所有啟用規則的商品，其他分頁及空分頁仍會監控 |
| 觸發語意 | 新取得報價符合 ≥ / ≤ 即觸發，不要求先從另一側穿越 |
| 防止舊價誤報 | 報價時間必須晚於建立／重新啟用時間，且距本機現在不超過 30 分鐘（容許 5 秒時鐘誤差）；無時間、失敗、Fugle 試撮或另一時段失敗標星報價不觸發 |
| 通知 | App 內彈窗，不阻擋行情輪詢；可選提示音，不是 Windows 系統通知 |
| 儲存 | 規則、啟用狀態、最近一次觸發紀錄保存在 settings.json |
| 移除商品／分頁 | 通知規則獨立保存，仍會監控；請在通知管理刪除或暫停 |

**限制：** App 必須執行且可取得行情；關閉、休眠、網路中斷時不會通知。Yahoo 等延遲行情可能使通知延遲或漏報，輪詢也可能錯過兩次查詢間的短暫到價。已處於目標範圍的商品須等待規則建立後的新報價才會通知；不是券商下單、停損或保證即時的風控服務。新增其他分頁規則會增加 API 請求量（每輪至多 30 檔當前商品 + 30 筆規則去重後的商品），請依行情方案調整間隔。通知視窗可由使用者關閉，已觸發狀態仍可在管理頁查看。

### 自訂顯示欄位（v0.7）

從設定 → 顯示欄位，或按 `Ctrl+D`（跑馬燈亦可從右鍵選單開啟）。每種模式可獨立勾選；商品名稱固定保留。

![自訂顯示欄位](docs/images/columns-v07.png)

| 欄位 | 迷你 | 詳細 | 單檔 | 跑馬燈 |
| --- | --- | --- | --- | --- |
| 代號、價格、漲跌幅、漲跌金額、時間 | 可選 | 可選 | 可選 | 可選 |
| 高 / 低、走勢、來源 | 可選 | 可選 | — | — |
| 名稱 | 固定 | 固定 | 固定 | 固定 |

- 字體大小 8–14 pt（迷你、詳細、單檔）；列上下留白 0–8 px（清單及單檔）；迷你走勢寬度 48–120 px（詳細模式另加 22 px）。跑馬燈維持原字體及高度，欄位可自由減少。
- 詳細模式同時選時間與來源時合併成一欄；其他模式依欄位逐一呈現。
- 欄位順序固定，不支援拖曳欄位；仍可拖曳商品列及快速刪除。
- 按「套用並儲存」立即生效；「恢復預設」後仍需按套用。設定影響所有分頁的同一模式，不會刪除自選股票或到價規則。
- 例如迷你模式只保留價格、漲跌幅及時間，即可縮小視窗。過窄的迷你或詳細模式可用底部水平捲軸檢視完整欄位。

### 手動編輯自選清單

每行：市場|代號|名稱。亦可在設定透過文字行排序或刪除，每分頁支援 0~30 項。

```text
TW|2330|台積電
TW|6488.TWO|環球晶
TW|0050|元大台灣50
TW|^TWII|加權指數
US|NVDA|輝達
US|^IXIC|NASDAQ
US|^SOX|費半
US|^GSPC|S&P 500
US|^DJI|道瓊
FUT|TXF1!|台指期近月
```

## 行情來源與限制

| 商品 | Yahoo Finance（免 Key） | Fugle（需 Key / 權限） |
| --- | --- | --- |
| 台股（上市、上櫃、ETF） | 支援，可能延遲 | 優先使用，失敗回退 Yahoo |
| 台灣加權指數 | 支援 | 嘗試 Fugle，失敗回退 Yahoo |
| 美股與美國指數 | 支援，依來源時效 | 未整合 |
| 台指期近月 `TXF1!` | 不支援 | 日盤、夜盤，需要期權行情權限 |

**刷新頻率不等於資料即時性。** 預設每輪完成後 30 秒再查詢，設定可調整 15–600 秒；實際時間仍受 API、網路及交易時段影響。

- Yahoo Finance chart：免 key 試用，非正式公開 API，可能被限流或改版。
- 台股依 Yahoo 公告可能延遲 20 分鐘；其他指數、美股依交易所及資料商而異。
- Yahoo 只顯示一般交易時段最後報價，不包含美股盤前盤後。
- Fugle 官方 REST API：需自行申請 API Key 且具有適當行情權限。
- 提供 Key 後台股優先查 Fugle，失敗改 Yahoo 並標示來源。
- 台指期近月需 Fugle Key 與期權行情權限。沒有 key 時顯示未取得，不偽造價格。
- 同時查詢台指期日盤與夜盤，採用最後成交時間較新的行情；若另一時段查詢失敗，標星號。
- 漲跌依行情商定義，可能含試撮；Fugle 試撮有標記。
- 預設每輪完成後 30 秒再查詢；實際更新速度取決於來源、網路、服務方案及 API 限流。
- 報價時間為台灣時間，不是本機查詢時間；休市仍可能保留上一交易日行情。
- 查詢失敗保留舊資料並標星號；點擊查看詳細狀態。沒有資料顯示 —。
- 僅供個人行情觀察，遵循資料商條款及公司電腦使用政策；不提供下單功能。

- Fugle 分時 K 線需對應端點的行情權限，請確認方案速率限制。每檔台股／期貨在快取失效時最多額外嘗試一次 K 線查詢；查詢失敗會在下輪重試。大量自選股票建議適度延長查詢間隔。休市可能顯示上一交易時段的資料，請確認時間。

### 參考文件

- <https://developer.fugle.tw/docs/data/http-api/intraday/quote/>
- <https://developer.fugle.tw/docs/data/http-api/intraday/candles/>
- <https://developer.fugle.tw/docs/data-futopt/http-api/intraday/candles/>
- <https://developer.fugle.tw/docs/data-futopt/http-api/intraday/quote/>
- <https://help.yahoo.com/kb/finance/article-exchanges-data-delays-sln2310.html>
- [TWSE OpenAPI](https://openapi.twse.com.tw/)：台股搜尋名錄。
- [TPEx OpenAPI](https://www.tpex.org.tw/openapi/)：上櫃搜尋名錄。
- [PyInstaller](https://pypi.org/project/pyinstaller/)：EXE 打包工具。

### 行情標記

| 標記 | 意義 |
| --- | --- |
| `~` | Yahoo 行情，可能延遲或未保證即時 |
| `*` | 保留舊值或期貨另一時段查詢失敗 |
| `!` | 未取得行情或有查詢錯誤 |
| `—` | 欄位不可用 |

## 設定與資料安全

Windows 個人設定保存於：

```text
%LOCALAPPDATA%\MiniMarket\settings.json
```

此檔案包含分頁、股票、顯示模式、視窗位置、刷新頻率、透明度、欄位偏好、到價規則、最近觸發紀錄、輪播及常駐偏好等，不需要放在 Repository 內。從 v0.1–v0.3 單一清單升級會自動轉入「分頁 1」，v0.4–v0.9 設定可直接沿用，缺少的欄位、通知、輪播與常駐設定採預設值。更新前建議備份設定；不要使用舊版本覆寫多分頁設定。

### v1.0 備份、復原與版本管理

從「設定 → 備份 / 維護 / 版本」、跑馬燈右鍵選單或 `Ctrl+B` 開啟維護視窗。

| 操作 | 說明 |
| --- | --- |
| 匯出設定 | 選擇 JSON 路徑，包含所有自選分頁、排序、欄位、通知規則及顯示偏好，不含 API Key、Windows Run 登錄或行情快取。匯出檔仍屬私人資料。 |
| 匯入設定 | 驗證分頁、商品及通知資料後詢問確認；取代目前設定，而非合併。先關閉其他編輯或通知視窗。 |
| 匯入前備份 | `settings.json.preimport` 保留匯入前的完整設定，可再手動匯入；舊備份中的已啟用通知可能重新觸發。 |
| 自動備份 | `settings.json.bak` 保存上一份有效設定（不是永久歷史紀錄）。採同資料夾暫存檔、flush/fsync、原子替換。 |
| 損壞復原 | 主檔無法解析或結構不合法時載入有效 `.bak`；損壞檔保留為 `settings.json.corrupt-*`。無有效備份才回到預設值並提示。部分舊版非必要欄位仍依相容規則正規化。 |
| 診斷記錄 | `minimarket.log`，每檔 256 KiB、最多 2 份輪替備份；記錄設定儲存、背景批次及 GUI 回呼的錯誤類型，不寫入 API Key、URL 或行情內容。 |
| 檢查更新 | 輸入自己公開 GitHub Repository 的 `owner/repository`，點擊「檢查更新」，以正式 Release 的數字版本比較。只在使用者同意時開啟 Releases，不下載、不執行更新。 |

私有 Repository、尚未建立正式 Release、網路失敗或 API 限流時，更新檢查會顯示失敗；可直接登入 GitHub 查看。未指定預設遠端 Repository，因每個使用者的 GitHub 帳號不同。更新檢查不需要 GitHub Token。參考 [GitHub Releases REST API](https://docs.github.com/en/rest/releases/releases#get-the-latest-release)。

![維護工具（Linux 虛擬桌面）](docs/images/maintenance-v10.png)

### 行情恢復策略

- HTTP 408 / 500 / 502 / 503 / 504、逾時及暫時性連線失敗，最多立即重試一次（間隔 0.75 秒）。每次連線 timeout 8 秒，不會阻塞 Tk 主執行緒。
- 429 / 403、無效 JSON 或帶有 Retry-After 的 HTTP 錯誤，不立即重試；後續正常輪詢仍可能發出請求。這不是完整的逐來源限流器，也不會繞過行情商的權限。
- 整批無有效新報價時，自動輪詢延長至 2 倍、4 倍等，最多 300 秒（若原間隔已超過 300 秒則保留原間隔）。取得有效報價後恢復設定間隔。手動刷新及切換分頁仍可觸發查詢。
- 比既有來源時間更舊或遺失時間的新結果，不覆蓋已有時間的報價，也不觸發通知；舊值保留並標示異常。新一輪取得有效行情後解除錯誤標示。
- 不保證交易所資料即時、不補發離線期間漏掉的通知，也不支援券商交易下單。

### Fugle API Key

可以在 App 設定輸入（僅該次執行有效），或在 PowerShell 以環境變數傳入：

```powershell
$env:FUGLE_API_KEY = "YOUR_API_KEY"
py -3 mini_market.py
Remove-Item Env:FUGLE_API_KEY
```

請替換成自己的有效 Key，避免將它貼到 GitHub、Issue、截圖或共享終端紀錄。API Key 不會由 App 寫入 `settings.json`。不需在 GitHub Actions 設定 Fugle Secret，測試使用模擬行情。`.gitignore` 排除設定、常見秘密檔案、虛擬環境及打包產物，但無法防止把 Key 直接寫入原始碼或提交已被追蹤的秘密檔案。若 Key 曾公開，請撤銷及重新申請。

## 專案結構

```text
MiniMarket/
├── .github/
│   ├── workflows/ci.yml          # CI：測試與 Windows EXE 打包
│   ├── ISSUE_TEMPLATE/           # Bug / Feature 範本
│   └── PULL_REQUEST_TEMPLATE.md
├── tests/
│   ├── __init__.py
│   ├── test_market.py            # 行情解析、來源及時段
│   ├── test_gui.py               # 模式切換與跑馬燈
│   ├── test_search.py            # 股票搜尋與預覽
│   ├── test_pages.py             # 分頁及設定遷移
│   ├── test_rows.py              # 時間、刪除、排序
│   ├── test_sparkline.py         # 分時資料、快取與 GUI
│   ├── test_v07.py               # 通知、欄位設定、GUI
│   ├── test_rotation.py          # 輪播策略、計時器、GUI
│   ├── test_desktop.py           # 常駐策略、模擬系統匣與 Windows kernel
│   └── test_maintenance.py       # 設定復原、重試、版本檢查與 GUI
├── docs/images/                 # 模擬行情介面截圖
├── mini_market.py                # 行情、Tkinter App
├── windows_integration.py        # Windows tray / Run / Mutex / Event
├── maintenance.py                # 原子寫入、有限重試、版本比較
├── assets/                       # App Icon (PNG / ICO)
├── requirements.txt              # Windows 執行依賴
├── Start.bat                     # 啟動 App
├── Build_EXE.bat                 # 本機 EXE 打包
├── requirements-build.txt        # 打包依賴
├── VERSION                       # 專案版本
├── README.md
├── CHANGELOG.md
├── CONTRIBUTING.md
├── .gitignore
└── .gitattributes
```

### 程式架構

```mermaid
flowchart LR
    A[股票搜尋] --> B[TWSE / TPEx 名錄]
    A --> C[Yahoo Search]
    N[分頁輪播計時器 / 暫停條件] --> D[目前自選分頁]
    D --> E[背景行情查詢]
    K[啟用的到價規則] --> E
    H --> L[價格條件判斷 / 通知]
    M[各模式欄位設定] --> I
    E --> F[Fugle REST]
    E --> G[Yahoo Chart]
    E --> H[GUI 訊息佇列]
    H --> I[Mini / Single / Full / Ticker]
    D --> J[本機 settings.json]
```

`mini_market.py` 內含行情與搜尋函式、設定載入與儲存、Tkinter `App` 及搜尋視窗；網路查詢由背景執行緒處理，再將結果交回 GUI。`windows_integration.py` 將系統匣執行緒的操作以 Queue 交由 Tk 主執行緒執行，並集中管理 Windows 登錄與單一個體。

## 測試與驗證

在專案根目錄執行（GUI 測試需要可用圖形桌面）：

```bash
python -m unittest discover -s tests -v
```

僅執行基本行情測試：

```bash
python -m unittest tests.test_market -v
```

Linux 無桌面環境（需 Tkinter、Xvfb、xauth）：

```bash
xvfb-run -a -s '-screen 0 1280x1024x24' python -m unittest discover -s tests -v
```

| 驗證項目 | 結果 |
| --- | --- |
| 59 項 v0.9 可執行回歸測試 | PASS（Linux / Xvfb） |
| 11 項 v1.0 新增測試 | PASS（共 70 項） |
| 1 項 Windows 原生命名 Mutex / Event 測試 | Linux 跳過；已納入 Windows CI，尚未執行 |
| GitHub-hosted Actions | 尚未推送執行 |
| Windows 實機 / EXE 打包與執行 | 尚未驗證 |
| 有效 API Key / 實際網路連線 | 尚未驗證 |

## GitHub 維護與發布

**發布門檻：** 本包為 v1.0.0 候選原始碼，CI 及 Windows 實機驗收、正式行情 API 驗證完成前，請勿宣稱已完成正式穩定版驗收。可先建立 `v1.0.0-rc.1` 測試 tag 或直接使用 Actions artifact；確認後再建立 `v1.0.0` 正式 Release。

### 第一次建立 Repository

建議名稱 `MiniMarket`；先建立 Private Repository，避免意外公開尚未確認授權的程式或個人資料。建立空 Repository（不要預先加入 README、.gitignore 或 License）。

解壓後，在包含 `README.md` 與 `.github` 的 **MiniMarket 根目錄** 開啟命令列：

```bash
git init
git add .
git diff --cached --stat
git diff --cached
git commit -m "Initial GitHub repository for Mini Market v1.0.0"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/MiniMarket.git
git push -u origin main
```

請替換 `YOUR_USERNAME`；提交前檢查 staged diff 未包含個人設定或 API Key。也可以使用 GitHub Desktop 將解壓後的資料夾作為本機 Repository 再 Publish。若已有遠端 Repository，請先 clone，再複製本專案內容，避免覆寫原始提交歷史。

### GitHub Actions

`.github/workflows/ci.yml` 在 `main` 的 push、PR、`v*` tag push 或手動觸發時運作：

1. Ubuntu runner：安裝虛擬桌面、編譯檢查 Python、執行全部測試（70 項 Linux 可執行；另 1 項 Windows 專用）。
2. 測試通過後，Windows x64 runner：執行基本行情單元測試、安裝指定 PyInstaller、打包 EXE、產生 SHA-256 校驗檔。
3. 上傳 `MiniMarket-Windows-x64` artifact（保存 30 天，仍受 GitHub 方案及政策限制）。不會自動公開 Release。

工作流程只給 `contents: read` 權限，不需額外 API Key。GitHub Actions 執行方式參考 [官方 Python CI 文件](https://docs.github.com/en/actions/tutorials/build-and-test-code/python) 及 [Artifacts 文件](https://docs.github.com/en/actions/tutorials/store-and-share-data)。

### 後續開發與版本發布

詳細維護方式見 [CONTRIBUTING.md](CONTRIBUTING.md)，版本記錄見 [CHANGELOG.md](CHANGELOG.md)。更新程式及文件後，提交、推送，再建立對應 tag，例如首次發布：

```bash
git tag -a v1.0.0 -m "Mini Market v1.0.0"
git push origin v1.0.0
```

待 tag 對應的 Actions 成功，下載 EXE 與 SHA256SUMS.txt；Windows 實機測試通過後，在 GitHub 的 Releases 頁面手動建立該 tag 的 Release 並附上兩個檔案。不需將 EXE 或 ZIP commit 到 Git。

在 Windows PowerShell 可核對下載檔案的 SHA-256（在 EXE 所在資料夾執行）：

```powershell
Get-FileHash .\MiniMarket.exe -Algorithm SHA256
```

與 `SHA256SUMS.txt` 比對；校驗檔不等於程式簽章。

## 常見問題

| 問題 | 處理方式 |
| --- | --- |
| Start.bat 無法啟動 | 安裝 Python 及 Tcl/Tk；在 CMD 用 `py -3 mini_market.py` 查看錯誤 |
| 找不到台指期報價 | 檢查 Fugle API Key、期權行情權限與網路 |
| 股價與券商不同 | 查看報價來源、時間、交易時段與延遲標記 |
| 搜尋不到股票 | 確認代號或名稱、上市／上櫃後綴，並檢查來源連線 |
| 如何調整順序？ | 迷你或詳細模式按住列左側把手上下拖曳 |
| 如何刪除股票？ | 迷你或詳細模式滑鼠移入後按 ×（只刪目前頁） |
| 如何回到一般視窗？ | 跑馬燈右鍵切換模式，或視窗取得焦點時按 Esc |
| 找不到系統匣圖示 | 展開工作列 ^；確認 pystray/Pillow 已安裝。可再次執行 App 喚回原視窗 |
| 不再需要登入啟動 | 取消 Windows 常駐設定的登入啟動勾選並套用；Windows 啟動應用程式也可停用 |
| 重複執行沒有新視窗 | v0.9 的單一執行個體設計；重複手動啟動會恢復既有視窗 |
| 設定出現異常 | 關閉程式後備份並重新命名 settings.json，再啟動重建預設值 |
| Windows 顯示安全提示 | EXE 尚未簽章；核對來源、SHA-256 並遵循公司資安政策，不建議關閉防護 |

## 授權與注意事項

本專案目前尚未指定開源授權，不包含 LICENSE；公開 Repository 或重散布前請由維護者確認程式碼、第三方套件與行情資料的授權及使用條款。不要假定可自由商業利用或重散布行情資料。

本工具僅供行情觀察，不保證價格即時、完整或正確，不能取代券商正式行情與下單系統。請遵循行情供應商條款及工作場所的軟體使用規定。


### v1.0 Windows 實機驗收（發布前）

- [ ] Python 原始碼及 EXE 分別啟動，確認右下角 Mini Market 圖示與左鍵 / 右鍵。
- [ ] 四種模式縮至系統匣再恢復，驗證位置、模式、股票及輪播。
- [ ] 最小化與 X 行為符合設定，系統匣失敗時不會失去主視窗。
- [ ] 已縮至匣時重複執行，只有一個邏輯 App；確認沒有重複 API 查詢。
- [ ] 啟用 / 停用登入啟動，登出再登入或重開機確認行為；含空格路徑。
- [ ] 縮至匣後觸發模擬到價通知，恢復後可查看紀錄。
- [ ] Explorer 重啟、Windows DPI 變更、關閉與重新啟動，無殘留系統匣或阻擋。
- [ ] 斷網、恢復網路、API 無權限及限流；確認舊值標記及到價通知沒有誤觸發。
- [ ] 匯出／匯入設定、損壞主檔復原、無寫入權限、搬移 EXE。
- [ ] 公開 GitHub Release 查詢、EXE 圖示與 SHA-256 校驗；確認 Windows SmartScreen 行為。
- [ ] 檢查公司資安規範、行情來源及第三方套件授權後才對外發布。

新增第三方依賴 [pystray](https://pypi.org/project/pystray/)（LGPL-3.0）、[Pillow](https://pypi.org/project/Pillow/)（HPND）。公開或分發 EXE 前請檢查適用授權及重新連結／替換庫等義務；目前 GitHub 建議 Private、正式 Releases 手動審核。
