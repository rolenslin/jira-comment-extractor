// Optional defaults for the hosted copy. Everything here is public information
// (an OAuth client ID is not a secret), so it is safe to commit.
// Leave a value empty to be asked in the page instead.
window.JIRA_TOOL_CONFIG = {
  // Paste your OAuth client ID here once, and everyone using your GitHub Pages
  // address skips the Google setup step. Example:
  //   "123456789-abcdefg.apps.googleusercontent.com"
  googleClientId: "",

  // Jira proxy for the Jira features: your Cloudflare Worker address, e.g.
  //   "https://jira-proxy.your-name.workers.dev"
  // Empty = use jira-bridge.py on this computer (http://127.0.0.1:8000).
  // Each person can also just paste the address into the page once.
  bridgeUrl: "https://jira-proxy.rolens-lin.workers.dev/"
};
