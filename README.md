# Jira Spreadsheet Integrator — GitHub Pages 版

放到 GitHub Pages 後，用 `https://<帳號>.github.io/<repo>/` 直接開啟，**不需要在本機架伺服器**，
Google 登入與 Google Drive 同步即可使用。

| 功能 | 在 GitHub Pages 上 | 需要本機程式？ |
|---|---|---|
| Integrate（Step 1–3）、Local File Sync | 可用 | 否 |
| **Google Drive 同步**（含 Google Sheets） | 可用 | **否** |
| Fetch from Jira / Push Updates to Jira | 可用 | 不需要本機；需一個免費 Cloudflare Worker 代理（見第三節） |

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

## 三、Jira 功能：免本機，用 Cloudflare Worker 當代理（一次性，約 3 分鐘）

Jira Cloud 不接受網頁直接呼叫（沒有 CORS，Atlassian 官方也確認），所以 Jira 功能一定要經過一個小代理。
把代理放在雲端的免費 Cloudflare Worker，之後只用 GitHub Pages 就能做所有事，不必在本機開任何東西。

1. 註冊／登入 [Cloudflare](https://dash.cloudflare.com/)（免費方案即可，不需信用卡）。
2. **Workers & Pages → Create → Create Worker** → 取名（例如 `jira-proxy`）→ Deploy。
3. 點 **Edit code**，刪掉預設程式，貼上 `worker/jira-proxy-worker.js` 的全部內容 → **Deploy**。
4. 複製 Worker 網址（`https://jira-proxy.<你的名稱>.workers.dev`）。
5. 打開 GitHub Pages 頁面，Jira 區塊紅色提示框裡貼上網址 → **Save & check**，提示消失即完成
   （會記在瀏覽器；想讓全組免貼，把網址寫進 `config.js` 的 `bridgeUrl` 後 commit）。

- 安全：Worker 只允許 `*.github.io` 來源、只轉發到 `*.atlassian.net` / `*.jira.com` 的 `/rest/...`，
  不儲存也不記錄任何內容；Jira email 與 token 只在記憶體中組成 Authorization 標頭。
  Worker 在你自己的 Cloudflare 帳號下，資料不會經過第三方。
  若公司政策不允許資料經過 Cloudflare，請改用下面的本機 bridge。
- 自訂網域：Worker → Settings → Variables 新增 `ALLOWED_ORIGINS=https://你的網域`。
- 免費額度每天 10 萬次請求，遠超過使用量。

### 備用：本機 bridge

不想用 Cloudflare 時，下載 repo 後雙擊 `start-server-windows.bat`（Mac 用 `.command`），
頁面的代理欄位留空即可自動連 `http://127.0.0.1:8000`。瀏覽器若詢問是否允許存取本機裝置，選「允許」。
（`python3 jira-bridge.py --no-browser` 可不自動開瀏覽器；自訂網域用 `JIRA_BRIDGE_ORIGINS`。）

## 四、更新版本

直接覆蓋 repo 的 `index.html` 並 commit，Pages 會自動重新發佈（可能需要強制重新整理）。

## 檔案

| 檔案 | 作用 |
|---|---|
| `index.html` | 主程式（GitHub Pages 入口） |
| `config.js` | 選填：預設 Google Client ID／bridge 位址 |
| `worker/jira-proxy-worker.js` | Jira 代理（貼到 Cloudflare Worker） |
| `jira-bridge.py`、`start-server-*` | 備用：本機 bridge（也可本機離線使用整個工具） |
| `RUNBOOK.md` | 詳細操作與疑難排解（本機模式） |
| `Jira_Issue_List_example.xlsx` | 範例檔 |
