# Jira Spreadsheet Integrator — GitHub Pages 版

放到 GitHub Pages 後，用 `https://<帳號>.github.io/<repo>/` 直接開啟，**不需要在本機架伺服器**，
Google 登入與 Google Drive 同步即可使用。

| 功能 | 在 GitHub Pages 上 | 需要本機 bridge？ |
|---|---|---|
| Integrate（Step 1–3）、Local File Sync | 可用 | 否 |
| **Google Drive 同步**（含 Google Sheets） | 可用 | **否** |
| Fetch from Jira / Push Updates to Jira | 可用 | 是（Jira 擋瀏覽器直連） |

資料只在瀏覽器內處理；Google 權杖與 Jira token 都不會上傳到 GitHub。

## 一、部署到 GitHub Pages（約 3 分鐘）

1. 在 GitHub 建立新 repo（Public；私人 repo 需要付費方案才有 Pages）。
2. 把本資料夾所有檔案上傳到 repo 根目錄（`index.html` 必須在根目錄）。
3. Repo → **Settings → Pages** → Source 選 **Deploy from a branch**，Branch 選 `main` / `/ (root)` → Save。
4. 約 1 分鐘後網址出現：`https://<帳號>.github.io/<repo>/`。

> 帳號含大寫時，Google 要求的 origin 一律用小寫：`https://<帳號小寫>.github.io`。

## 二、設定 Google Drive（只做一次）

1. [Google Cloud Console](https://console.cloud.google.com/) 建立／選擇專案。
2. 啟用 **Google Drive API**。
3. **OAuth 同意畫面**：
   - 公司 Google Workspace 帳號 → User Type 選 **Internal**（最簡單，同網域的人都能登入）。
   - 個人帳號 → External + **Testing**，並把要使用的人加到 **Test users**。
   - 應用程式名稱不可含 Google 商標字樣（例如 "Google"），否則會出現「應用程式名稱不符合 Google 規定」。
4. **憑證 → 建立憑證 → OAuth 用戶端 ID → Web application**。
5. **Authorized JavaScript origins** 新增**一筆**：`https://<帳號小寫>.github.io`
   （只填 origin：不要路徑、不要結尾斜線；Redirect URIs 留空）。
6. 複製 Client ID，貼到頁面 Cloud Sync 的欄位；或寫進 `config.js` 的 `googleClientId`，
   之後所有使用這個網址的人都不必再設定（Client ID 不是機密，可以 commit）。

使用：Cloud Sync → Sign in with Google → 貼上 Drive／Google Sheets 連結 → Fetch & Sync。
（頁面的 Setup 精靈會顯示並複製要貼的 origin。）

## 三、Jira 功能（可選）

Jira Cloud 不接受網頁直接呼叫，需在**自己的電腦**跑 bridge：

1. 把 repo 下載（或 clone）到本機。
2. 雙擊 `start-server-windows.bat`（Mac 用 `start-server-mac.command`）。視窗保持開啟。
3. 回到 GitHub Pages 頁面使用 Jira 功能；頁面會自動連到 `http://127.0.0.1:8000`。

- Chrome／Edge 可能詢問是否允許此網站存取本機裝置的應用程式 → 選 **允許**。
- 只想開 bridge 不開瀏覽器：`python3 jira-bridge.py --no-browser`。
- 自訂網域：啟動前設定 `JIRA_BRIDGE_ORIGINS=https://你的網域`。
- bridge 只接受 `*.github.io`、localhost 與上述白名單來源的請求。
- 公司網路需要 proxy：見 `start-server-*` 內的 `HTTPS_PROXY` 說明。

## 四、更新版本

直接覆蓋 repo 的 `index.html` 並 commit，Pages 會自動重新發佈（可能需要強制重新整理）。

## 檔案

| 檔案 | 作用 |
|---|---|
| `index.html` | 主程式（GitHub Pages 入口） |
| `config.js` | 選填：預設 Google Client ID／bridge 位址 |
| `jira-bridge.py`、`start-server-*` | 本機 bridge（Jira 功能；也可本機離線使用整個工具） |
| `RUNBOOK.md` | 詳細操作與疑難排解（本機模式） |
| `Jira_Issue_List_example.xlsx` | 範例檔 |
