# Jira Spreadsheet Integrator — Runbook

版本:v8 · 最後更新:2026-09-02

這份文件涵蓋日常操作、首次設定、以及故障排除。給第一次接手的人:先讀「快速上手」和「每日操作」兩節就夠了。

---

## 1. 這個工具做什麼

兩個獨立功能,由畫面最上方的分頁切換:

| 分頁 | 方向 | 用途 |
|---|---|---|
| **Integrate Spreadsheets** | Jira → Excel | 把 Jira 的 issue 資料整理成固定格式,並可合併進既有的 master 檔(本機或 Google Drive) |
| **Push Updates to Jira** | Excel → Jira | 把表格裡的處理記錄發成 Jira 留言,並更新 Priority / Status / Labels / Assignee |

---

## 2. 檔案清單

四個檔案**必須放在同一個資料夾**,缺一個就無法運作:

| 檔案 | 作用 |
|---|---|
| `index.html` | 主程式(所有介面與邏輯) |
| `jira-bridge.py` | 本機橋接程式:提供網頁 + 轉發 Jira API 請求 |
| `start-server-windows.bat` | Windows 啟動器(雙擊) |
| `start-server-mac.command` | macOS / Linux 啟動器(雙擊) |

**環境需求**:Python 3(Windows 若未安裝,啟動器會顯示下載連結)、Chrome 或 Edge。

---

## 3. 快速上手(每次使用)

1. **雙擊 `start-server-windows.bat`**(Mac 用 `.command`)。
2. 會跳出一個命令視窗並自動開啟瀏覽器,網址列應為 `http://localhost:8000/index.html`。
3. **命令視窗要保持開啟**——關掉它,Jira 相關功能就會失效。
4. 用完直接關閉視窗(或按 Ctrl+C)。

> **不要直接雙擊 HTML 檔。** 從 `file://` 開啟時,Google 登入和 Jira 連線都會被封鎖(Google 會回 `Error 400: invalid_request, origin=file://`)。Local File Sync 仍可用,其餘功能不行。

---

## 4. 首次設定(各做一次即可)

### 4.1 Jira API token(Push 功能與 Fetch from Jira 都需要)

1. 在 Jira 連線區按 **Get API token**,會開啟 Atlassian 的 token 管理頁。
2. 建立 token 並複製。
3. 回到工具,填入:
   - **Jira site**:`https://metainfra.atlassian.net`
   - **Atlassian account email**:你的公司 email
   - **API token**:剛才複製的字串
4. 勾選 **Remember the token in this browser** 可免去下次重貼(不勾則只保留當次瀏覽器工作階段)。
5. 按 **Connect & load projects**。成功會顯示你的名字和專案數量。

### 4.2 Google Drive 憑證(只有要用 Drive 讀寫時才需要)

1. 在 Google Drive Sync 分頁按 **Start setup**。它會複製兩行網址到剪貼簿,並開啟 Google Cloud Console。
2. 在 Google Cloud Console:
   - 啟用 **Google Drive API**
   - 建立憑證 → **OAuth client ID** → 類型選 **Web application**
   - **Authorized JavaScript origins** 按「新增 URI」**兩次**,分別貼上:
     ```
     http://localhost
     http://localhost:8000
     ```
   - 儲存
3. 複製產生的 client ID,貼回工具,按 **Save credential**。
4. 之後每次同步時,Google 會彈出自己的登入視窗要求授權。**密碼只輸入在 Google 的頁面上**,工具看不到也不會儲存。

> 變更 Google 憑證設定後可能需要 5 分鐘到數小時才生效。若立刻測試失敗,等一下再用無痕視窗重試。

---

## 5. 每日操作

### 5.1 Integrate Spreadsheets(產出報表 / 更新 master)

| 步驟 | 動作 |
|---|---|
| **1. Reference Format** | 用內建的 `reference.xlsx`,或按 **Upload Custom** 上傳自己的格式範本 |
| **2. 資料來源** | 二選一(見下) |
| **3. Integrate & Download** | 產出一份整合後的 `.xlsx` 並下載 |
| **4. 合併進 master**(選用) | `Local File Sync` 或 `Google Drive Sync` |

**Step 2 兩種來源**

- **Upload Exported File**:上傳 Jira 匯出的 `.xlsx` / `.csv`。若 Jira 已連線,工具會自動把留言裡的 accountId 換回真實人名,標籤會顯示「N comment authors named via Jira」。
- **Fetch from Jira**(建議):選專案後按 **Fetch Issues from Jira**,直接抓所有 issue 與留言。留言作者從 API 取得,**不會出現亂碼帳號 ID**。可選填 JQL 過濾,例如:
  ```
  status != Done AND updated >= -30d
  ```

**Step 4 合併行為**

- 兩種同步都會跳出工作表選單,**由你決定合併進哪一個 worksheet**,其他工作表不受影響。
- 同步時會一併寫入 **New Updated**(儀表板統計)和 **System Mapping** 兩張工作表 —— master 原本沒有的話會自動建立,已存在則更新內容。成功訊息會列出實際寫入了哪幾張。
- **Issue key 會自動變成 Jira 超連結**,在 Excel / Google Sheets 裡點一下就會開啟該 issue。連結網址取自 Jira 連線欄位的站台位址(不必連線,填過就會記住);若該欄空白則不加連結。
- 新 issue 插入最上方,既有 issue 就地更新;留言依日期由新到舊排列,格式為 `日期;人名;內容`。
- 圖表會保留(以 `.xlsx` 為 master 時)。
- **Google Drive Sync 會覆寫雲端檔案**,但 Drive 會保留版本紀錄:檔案 → 版本記錄可還原。可勾選同時下載一份本機備份。

### 5.2 Push Updates to Jira(把處理記錄寫回 Jira)

前置條件:表格必須有 **Issue key** 欄位(比對依據)。

| 步驟 | 動作 |
|---|---|
| 1 | 確認 Jira 已連線(區塊右上顯示 `Jira connected`) |
| 2 | 選來源:**Local File** 或 **Google Drive**(此分頁對 Drive 檔案**唯讀**) |
| 3 | 按 **Choose local sheet with updates** / **Load sheet from Google Drive**,選工作表 |
| 4 | 選 **Project**(依 issue key 前綴自動分類)與 **Comment comes from**(哪一欄的內容要發成留言) |
| 5 | 勾選要更新的項目,每項後面會顯示「N rows have a value」 |
| 6 | 按 **Review changes** → 按鈕轉紅 → 再按一次 **Confirm** 才會真的寫入 |
| 7 | 看結果區:Rows / Updated / Partial / Skipped / Failed,以及每列的逐項明細 |

**寫入規則**

- **Issue key 和 Issue id 永遠不會被寫入**,程式層面已鎖定,只用來比對。
- **空白儲存格會跳過**,不會用空值清掉 Jira 上的既有內容。
- 沒勾的項目完全不送出。整列都沒東西可送的計入 Skipped,不呼叫 API。
- Labels 以逗號或分號分隔;Assignee 用顯示名稱查 accountId;Status 需存在對應的 transition。
- **Don't post a comment that is already on the issue**(預設開啟):發送前比對該 issue 現有留言,文字相同就跳過,標記為 `=`。同一份檔案重跑不會產生重複留言。

**結果符號**

| 符號 | 意義 |
|---|---|
| `✓` | 全部成功 |
| `⚠` | 部分成功(例如 status 改了,但 assignee 查不到人) |
| `=` | 無需變更(留言已存在) |
| `✕` | 失敗,後方顯示 Jira 的原始錯誤訊息 |

> **寫入 Jira 無法從這個工具復原。** 兩段式確認就是為此設計。第一次執行建議先只勾 Comment、只選少數幾列的檔案試跑。

---

## 6. 故障排除

### Google 登入相關

| 訊息 | 原因與處理 |
|---|---|
| `Error 400: invalid_request` + `origin=file://` | 用雙擊 HTML 開啟的。改用 start-server 啟動器。 |
| `Error 400: origin_mismatch` + `origin=http://localhost:8000` | 該組 OAuth 憑證沒有登記這個來源。依序檢查:① 是否貼到「已授權的重新導向 URI」而非「已授權的 **JavaScript 來源**」(最常見);② 編輯的是否為工具裡那組 client ID;③ 是否按了儲存;④ 是否還沒生效(等 5 分鐘,用無痕視窗);⑤ 憑證類型是否為 Web application(若編輯頁沒有 JavaScript 來源欄位就是建錯類型)。 |
| `已封鎖存取權` + 提到 OAuth 政策 | 通常是憑證類型錯誤或同意畫面未設定完成。公司帳號建議 User type 選「內部」。 |
| Drive 權限被拒 | Google Workspace 管理員可能封鎖未驗證的第三方應用程式存取 Drive,需請 IT 開放。 |

### Jira 相關

| 訊息 | 原因與處理 |
|---|---|
| `The local bridge is not running` | 命令視窗被關掉了,或網頁不是從 `localhost:8000` 開啟。重新執行啟動器。 |
| `Jira rejected the credentials (401)` | email 或 API token 錯誤/已撤銷。重新產生 token。 |
| `Jira refused this request (403)` | 帳號對該專案沒有權限。 |
| `Jira returned 404` | issue key 不存在或無權查看。檢查表格裡的 key 是否有錯字或多餘空白。 |
| `Could not reach ...: [WinError 10054] 遠端主機已強制關閉一個現存的連線` | 連線在 Jira 回應前被切斷,幾乎都是公司 proxy 或防火牆,不是 Jira 的問題。bridge 會自動改用 **Windows 網路堆疊**(PowerShell)重試,它支援 PAC 自動 proxy 與 proxy 帳號驗證,通常這樣就會通,命令視窗會顯示 `used the Windows network stack`。若仍失敗:① 向 IT 取得 proxy 位址,編輯 `start-server-windows.bat` 把 `REM set HTTPS_PROXY=...` 的 `REM` 移除並填入;② 或請 IT 將 `python.exe` 加入防火牆白名單。可用 `set JIRA_BRIDGE_TRANSPORT=powershell` 強制一律走系統網路堆疊。 |
| `Could not reach ...: [WinError 10060] 連線嘗試失敗...主機無法回應` | 連線被防火牆直接丟棄(不是被拒絕)。處理方式與 10054 相同 —— bridge 會自動改用 Windows 網路堆疊。這類主機的判斷結果會快取 2 分鐘,所以只會慢一次;連上 VPN 後不必重啟 bridge,等 2 分鐘或重開即可重新偵測。 |
| `A TLS certificate could not be verified` | 公司設備在做 TLS 檢查。向 IT 索取根憑證並安裝。 |
| `The host name could not be resolved` | 站台位址打錯,或 VPN 未連線。 |
| `no Jira user matches "..."` | Assignee 欄的名字和 Jira 顯示名稱不一致。改用 Jira 上的完整顯示名稱。 |
| `cannot move to "X" (available: ...)` | 該 issue 目前狀態無法直接轉到 X。訊息會列出可用的目標狀態。 |
| 留言人名變成 `557058:xxxx` 之類 | 這是 Jira 匯出檔的 accountId。改用 **Fetch from Jira**,或先連線 Jira 再上傳匯出檔(會自動換回人名)。 |

### System Mapping 工作表

| 症狀 | 原因與處理 |
|---|---|
| 同步後的檔案沒有 New Updated 工作表 | v8(2026-09-03 之後)已修正:舊版只在 master 原本就有這張工作表時才會更新,沒有就靜默跳過。更新 HTML 後重新同步即可。 |
| New Updated 的 Priority 統計只有 P0/P1/P2 而漏掉其他值 | 已修正:P0-P2 仍排在最前面,其餘實際出現的 Priority(High / Medium / Low 等)會接在後面,不再被排除。 |
| System Mapping 只有標題和欄位名稱,沒有資料 | 這張表是從 issue **描述**裡的 `Affected System(s):` 文字解析出來的。① 若資料來自 **Fetch from Jira**,請重新抓取(v8 起已包含 Description 欄位);② 若是上傳匯出檔,Jira 匯出時必須包含 Description 欄;③ 描述裡確實沒有這段文字時,表格會直接寫出原因。 |
| 只有部分 issue 被對應到系統 | 只有描述裡寫了 `Affected System(s):` 的 issue 會被列入。支援的寫法:`Affected System:`、`Affected Systems:`、`Affected System(s):`、全形冒號,以及前面帶次數如 `2/86`。 |

### Google Drive 檔案相關

| 訊息 | 處理 |
|---|---|
| `That link points to a folder` | 貼的是資料夾連結。開啟檔案本身再複製連結。 |
| `You have view-only access to "..."` | 向檔案擁有者要編輯權限。 |
| `That file was not found` | 檔案 ID 錯誤,或登入的 Google 帳號無權開啟。 |
| 同步後圖表消失 | master 是原生 Google Sheet。改用真正的 `.xlsx` 檔可保留圖表。 |

### 其他

| 症狀 | 處理 |
|---|---|
| 命令視窗一閃就關 | 沒安裝 Python。從 python.org 安裝(Windows 記得勾 Add to PATH)。 |
| `Could not start on port 8000` | 有其他程式佔用該 port,或前一個視窗還沒關。關掉後重試。 |
| `Cannot find "Issue key" column` | 選到的工作表沒有 Issue key 欄。重選正確的工作表。 |
| Issue key 沒有變成超連結 | Jira 連線區的 **Jira site** 欄位空白。填入 `https://metainfra.atlassian.net` 即可(不需按連線)。 |
| 點 Issue key 沒反應 | 同步產生的連結是 `HYPERLINK()` 公式。若該檔案的公式計算被關閉,開啟「公式 → 計算選項 → 自動」。 |
| 設定不見了 | 設定存在瀏覽器 localStorage。換瀏覽器、換電腦、或清除瀏覽資料都會遺失,需重新設定。 |

---

## 7. 資料與安全性

- **試算表內容不上傳到任何第三方**。所有解析與合併都在瀏覽器內完成。
- **Jira email 與 API token** 只傳給你自己電腦上的 `jira-bridge.py`,由它加上認證標頭轉發給 Jira。不寫入磁碟。
  - 為什麼需要這個橋接程式:Jira Cloud 不允許瀏覽器從其他來源直接呼叫 API,Atlassian 官方建議的做法就是透過自己的後端代理。
  - bridge 只接受 `/rest/...` 開頭的路徑、只允許 GET/POST/PUT、只允許 `*.atlassian.net` 與 `*.jira.com` 主機。
- **Google 密碼不會經過工具**,由 Google 自己的登入視窗處理;工具只取得當次有效的存取權杖(約一小時後失效,下次同步會重新授權)。
- 瀏覽器 localStorage 只存:Google client ID、Drive 檔案連結、Jira 站台與 email、專案選擇、以及(若你勾選)Jira API token。
- 自架 Jira(Server / Data Center)可用環境變數放行主機:
  ```
  JIRA_BRIDGE_EXTRA_HOSTS="jira.mycompany.com" python3 jira-bridge.py
  ```
- 公司 proxy 環境:bridge 直連時不支援 PAC 自動設定,但直連被阻斷時會自動改用 Windows 網路堆疊(PowerShell),該路徑支援 PAC 與 proxy 驗證。憑證透過環境變數傳遞,不會出現在命令列或處理程序清單中。也可手動指定 proxy:
  ```
  set HTTPS_PROXY=http://proxy.company.com:8080     (Windows)
  export HTTPS_PROXY=http://proxy.company.com:8080  (macOS/Linux)
  ```

---

## 8. 已知限制

- Google 憑證與 Drive 授權必須每台電腦、每個瀏覽器各設定一次。
- `drive` 屬於 Google 的受限範圍;公司政策可能需要管理員核准。
- 原生 Google Sheet 作為 master 時,需經匯出/匯入轉換,圖表與部分格式不會保留。
- Push 功能一次只處理一個專案(或選「All projects in this sheet」)。
- Push 的留言比對只忽略空白差異;文字改動一個字就視為新留言。累積式的 Action 欄會整格重新發送一次。
- Push 為逐列循序執行,數百列時需要幾分鐘。
- 寫入 Jira 無法從工具復原;Drive 覆寫可透過 Drive 版本紀錄還原。

---

## 9. 首次驗收清單

新環境部署後,依序確認:

- [ ] 雙擊啟動器,瀏覽器開在 `http://localhost:8000/...`
- [ ] Integrate 分頁:上傳一份 Jira 匯出檔 → Integrate & Download 產出檔案
- [ ] Local File Sync:選一份 master 副本 → 確認新 issue 有加入、留言順序正確
- [ ] Jira 連線成功,專案下拉選單有內容
- [ ] Fetch from Jira 抓到 issue,且留言作者是真實人名
- [ ] Google Drive Sync 成功寫回,且 Drive 版本記錄看得到前一版
- [ ] Push:用只有 1~2 列、只勾 Comment 的測試檔試跑,確認 Jira 上出現留言
- [ ] Push 重跑同一份檔案,確認顯示 `=` 而非重複發送
