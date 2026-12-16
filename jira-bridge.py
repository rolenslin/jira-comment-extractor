#!/usr/bin/env python3
"""
Jira Spreadsheet Integrator — local bridge.

Does two things:
  1. Serves this folder over http://localhost:8000 (Google sign-in needs http, not file://)
  2. Forwards Jira REST calls for the page, because Jira Cloud does not allow
     browser-to-Jira calls from other origins. Atlassian's own advice is to proxy
     through your own backend — that is all this does.

Your Jira email and API token are sent from the page to this script on your own
machine and used only to build the Authorization header for Jira. Nothing is
stored on disk and nothing is sent anywhere else.

Run:  python3 jira-bridge.py          (or just double-click the start-server script)
"""

import json
import os
import re
import shutil
import socket
import subprocess
import time
import sys
import urllib.error
import urllib.request
from base64 import b64encode
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 8000
PAGE = "index.html"
MAX_BODY = 2 * 1024 * 1024          # generous ceiling for a JQL/proxy request
JIRA_TIMEOUT = 60                   # seconds per Jira call

# Pages allowed to call this bridge from the browser (CORS). The hosted tool on GitHub Pages
# lives at https://<user>.github.io ; a custom domain can be added with
#   JIRA_BRIDGE_ORIGINS="https://tools.mycompany.com" python3 jira-bridge.py
ORIGIN_OK = re.compile(r"^(https://[a-z0-9-]+\.github\.io|https?://(localhost|127\.0\.0\.1)(:\d+)?)$", re.I)
EXTRA_ORIGINS = {o.strip().rstrip("/").lower()
                 for o in os.environ.get("JIRA_BRIDGE_ORIGINS", "").split(",") if o.strip()}


def origin_allowed(origin):
    return bool(ORIGIN_OK.match(origin)) or origin.rstrip("/").lower() in EXTRA_ORIGINS


# Only Atlassian Cloud sites, so this cannot be pointed at arbitrary hosts.
ALLOWED_HOST = re.compile(r"^[a-z0-9][a-z0-9._-]*\.(atlassian\.net|jira\.com)$", re.I)
# For self-hosted Jira (Server/Data Center) or local testing:
#   JIRA_BRIDGE_EXTRA_HOSTS="jira.mycompany.com,127.0.0.1:9099" python3 jira-bridge.py
EXTRA_HOSTS = {h.strip().lower() for h in os.environ.get("JIRA_BRIDGE_EXTRA_HOSTS", "").split(",") if h.strip()}

# Corporate networks often require a proxy. Browsers follow a PAC script automatically;
# Python does not, so the proxy has to be named explicitly:
#   set HTTPS_PROXY=http://proxy.company.com:8080     (Windows)
#   export HTTPS_PROXY=http://proxy.company.com:8080  (macOS/Linux)
# Without it the connection goes out directly and a firewall may reset it (WinError 10054).
PROXY_URL = (os.environ.get("JIRA_BRIDGE_PROXY")
             or os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or "").strip()


# Windows fallback transport. urllib connects directly and cannot follow a PAC
# script, so a corporate proxy resets it. PowerShell uses the system network stack,
# which does follow PAC and can authenticate to the proxy with the logged-in account.
# Credentials travel through environment variables, never the command line, so the
# API token does not show up in the process list.
TRANSPORT = os.environ.get("JIRA_BRIDGE_TRANSPORT", "auto").strip().lower()

PS_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
try { [Net.ServicePointManager]::SecurityProtocol =
        [Net.SecurityProtocolType]::Tls12 -bor [Net.SecurityProtocolType]::Tls11 } catch {}
$u = $env:JB_URL
$m = $env:JB_METHOD
$h = @{ Authorization = $env:JB_AUTH; Accept = 'application/json' }
$b = $env:JB_BODY
$args = @{ Uri = $u; Method = $m; Headers = $h; UseBasicParsing = $true; TimeoutSec = 60 }
if ($b) { $args['Body'] = $b; $args['ContentType'] = 'application/json' }
try {
  $p = [System.Net.WebRequest]::GetSystemWebProxy().GetProxy($u)
  if ($p -and $p.AbsoluteUri.TrimEnd('/') -ne ([Uri]$u).GetLeftPart([System.UriPartial]::Authority)) {
    $args['Proxy'] = $p.AbsoluteUri
    $args['ProxyUseDefaultCredentials'] = $true
  }
} catch {}
try {
  $r = Invoke-WebRequest @args
  $out = @{ status = [int]$r.StatusCode; body = [string]$r.Content }
} catch {
  $resp = $_.Exception.Response
  if ($resp -ne $null) {
    $sr = New-Object System.IO.StreamReader($resp.GetResponseStream())
    $out = @{ status = [int]$resp.StatusCode; body = $sr.ReadToEnd() }
  } else {
    $out = @{ status = 0; body = $_.Exception.Message }
  }
}
$out | ConvertTo-Json -Compress -Depth 3
"""


def powershell_available():
    return bool(shutil.which("powershell") or shutil.which("pwsh"))


# Any failure where no HTTP response ever arrived. A corporate firewall may drop
# packets (10060 timeout), reset the connection (10054), refuse it (10061) or hide
# external DNS behind the proxy — the OS network stack can get past all of these.
CONN_PROBLEM_MARKERS = (
    "10060", "10054", "10061", "10065", "10051", "10013",
    "timed out", "timeout", "reset", "refused", "unreachable",
    "getaddrinfo", "name or service", "no route to host", "network is down",
)


def is_conn_problem(text):
    low = str(text).lower()
    return any(m in low for m in CONN_PROBLEM_MARKERS)


# Remember per host whether a direct connection works, so the probe and the slow
# path happen once rather than on every call. The result expires so that connecting
# a VPN (or losing one) is picked up without restarting the bridge.
PROBE_TIMEOUT = float(os.environ.get("JIRA_BRIDGE_PROBE_TIMEOUT", "5"))
DIRECT_STATE_TTL = float(os.environ.get("JIRA_BRIDGE_STATE_TTL", "120"))
_direct_state = {}          # host -> (reachable: bool, checked_at: float)


def _cached_state(host):
    entry = _direct_state.get(host)
    if not entry:
        return None
    ok, at = entry
    if time.monotonic() - at > DIRECT_STATE_TTL:
        del _direct_state[host]
        return None
    return ok


def mark_direct_blocked(host):
    _direct_state[host] = (False, time.monotonic())


def is_direct_blocked(host):
    return _cached_state(host) is False


def direct_reachable(host):
    """Quick TCP check, so a blocked network fails in seconds rather than a minute."""
    cached = _cached_state(host)
    if cached is not None:
        return cached
    hostname, _, port = host.partition(":")
    try:
        with socket.create_connection((hostname, int(port or 443)), timeout=PROBE_TIMEOUT):
            _direct_state[host] = (True, time.monotonic())
            return True
    except OSError:
        mark_direct_blocked(host)
        return False


def request_via_powershell(url, method, auth_header, body_bytes):
    """Return (status, parsed_body) using the OS network stack, or raise RuntimeError."""
    exe = shutil.which("powershell") or shutil.which("pwsh")
    if not exe:
        raise RuntimeError("PowerShell is not available on this system.")
    env = dict(os.environ,
               JB_URL=url,
               JB_METHOD=method,
               JB_AUTH=auth_header,
               JB_BODY=(body_bytes.decode("utf-8") if body_bytes else ""))
    proc = subprocess.run(
        [exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", PS_SCRIPT],
        capture_output=True, text=True, timeout=JIRA_TIMEOUT + 30, env=env)
    raw = (proc.stdout or "").strip()
    if not raw:
        raise RuntimeError((proc.stderr or "PowerShell returned nothing").strip()[:300])
    try:
        env_out = json.loads(raw)
    except ValueError:
        raise RuntimeError(f"Unexpected PowerShell output: {raw[:200]}")
    status = int(env_out.get("status") or 0)
    text = env_out.get("body") or ""
    if status == 0:
        raise RuntimeError(str(text)[:300])
    try:
        return status, (json.loads(text) if text else {})
    except ValueError:
        return status, ({"raw": text[:400]} if text else {})


def build_opener():
    handlers = []
    if PROXY_URL:
        handlers.append(urllib.request.ProxyHandler({"https": PROXY_URL, "http": PROXY_URL}))
    else:
        # Fall back to whatever the OS reports (Windows registry / env vars)
        handlers.append(urllib.request.ProxyHandler())
    return urllib.request.build_opener(*handlers)


OPENER = build_opener()


def proxy_in_use():
    if PROXY_URL:
        return PROXY_URL
    found = urllib.request.getproxies()
    return found.get("https") or found.get("http") or ""


def host_allowed(host):
    return bool(ALLOWED_HOST.match(host)) or host.lower() in EXTRA_HOSTS


def jira_request(payload, _attempt=1):
    """Perform one Jira REST call described by the page and return (status, body)."""
    site = str(payload.get("site", "")).strip().rstrip("/")
    email = str(payload.get("email", "")).strip()
    token = str(payload.get("token", "")).strip()
    path = str(payload.get("path", "")).strip()
    method = str(payload.get("method", "GET")).strip().upper() or "GET"
    body = payload.get("body")

    scheme, _, rest = site.partition("://")
    if not rest:
        scheme, rest = "https", site
    host = rest.split("/")[0]
    # Plain http is only tolerated for a host you explicitly allowed (e.g. localhost)
    if scheme.lower() != "https" and host.lower() not in EXTRA_HOSTS:
        scheme = "https"

    if not host_allowed(host):
        return 400, {"error": f"'{host}' is not an Atlassian Cloud host "
                              "(expected something like yoursite.atlassian.net)."}
    if not email or not token:
        return 400, {"error": "Jira email and API token are both required."}
    if not path.startswith("/rest/"):
        return 400, {"error": "Only /rest/... Jira endpoints can be called."}
    if method not in ("GET", "POST", "PUT"):
        return 400, {"error": f"Method {method} is not allowed."}

    url = f"{scheme}://{host}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Basic " +
                   b64encode(f"{email}:{token}".encode("utf-8")).decode("ascii"))
    # (the same value is reused by the PowerShell transport below)
    req.add_header("Accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")

    auth_header = "Basic " + b64encode(f"{email}:{token}".encode("utf-8")).decode("ascii")

    # Forced transport, for networks where direct connections never work
    if TRANSPORT in ("powershell", "ps", "os") and powershell_available():
        try:
            return request_via_powershell(url, method, auth_header, data)
        except Exception as err:
            return 502, {"error": f"Windows network stack could not reach {host}: {err}"}

    # Already known to be unreachable directly: skip straight to the OS stack
    if TRANSPORT == "auto" and powershell_available() and is_direct_blocked(host):
        try:
            return request_via_powershell(url, method, auth_header, data)
        except Exception as err:
            return 502, {"error": f"Could not reach {host} directly, and the Windows network "
                                  f"stack also failed: {err}"}

    # First call for this host: a 5-second TCP probe beats waiting out a 60-second timeout
    if TRANSPORT == "auto" and _attempt == 1 and not direct_reachable(host):
        if powershell_available():
            try:
                result = request_via_powershell(url, method, auth_header, data)
                print(f"  (direct connection to {host} is blocked — using the Windows network stack)")
                return result
            except Exception as err:
                return 502, {"error": f"Could not reach {host}: no direct connection is possible "
                                      f"(a firewall appears to be dropping it), and the Windows "
                                      f"network stack also failed: {err}"}
        return 502, {"error": f"Could not reach {host}: the connection attempt was dropped, which "
                              f"normally means a corporate firewall or a proxy that has to be named. "
                              f"Set it in the start-server script: set HTTPS_PROXY=http://your-proxy:port"}

    try:
        with OPENER.open(req, timeout=JIRA_TIMEOUT) as resp:
            raw = resp.read()
            if not raw:
                return resp.status, {}          # e.g. 204 from a field update
            try:
                return resp.status, json.loads(raw)
            except ValueError:
                return resp.status, {"raw": raw.decode("utf-8", "replace")[:400]}
    except urllib.error.HTTPError as err:
        raw = err.read()
        detail = {}
        try:
            detail = json.loads(raw) if raw else {}
        except ValueError:
            detail = {"error": raw.decode("utf-8", "replace")[:400]}
        if err.code == 401:
            detail.setdefault("error", "Jira rejected the credentials (401). "
                                       "Check the email address and regenerate the API token.")
        elif err.code == 403:
            detail.setdefault("error", "Jira refused this request (403). "
                                       "The account may lack permission for that project.")
        elif err.code == 404:
            detail.setdefault("error", "Jira returned 404 for that endpoint or issue.")
        return err.code, detail
    except (urllib.error.URLError, OSError) as err:
        reason = getattr(err, "reason", err)
        text = str(reason)
        hint = ""
        # 10054 / ECONNRESET almost always means something between here and Jira cut
        # the connection: a proxy that has to be named, or a firewall blocking python.exe.
        if "10060" in text or "timed out" in text.lower() or "timeout" in text.lower():
            current = proxy_in_use()
            hint = (" The connection attempt was dropped rather than answered, which normally means"
                    " a corporate firewall or a proxy that has to be named explicitly."
                    f" Proxy currently used: {current or 'none'}."
                    " If your browser reaches Jira but this does not, set the proxy and restart:"
                    " set HTTPS_PROXY=http://your-proxy:port")
        elif "10054" in text or "reset" in text.lower() or "ConnectionReset" in type(reason).__name__:
            current = proxy_in_use()
            hint = (" The connection was reset before Jira answered. This is usually a corporate"
                    " proxy or firewall rather than Jira itself."
                    f" Proxy currently used: {current or 'none'}."
                    " If your browser reaches Jira but this does not, set the proxy explicitly and"
                    " restart: set HTTPS_PROXY=http://your-proxy:port")
        elif "certificate" in text.lower():
            hint = (" A TLS certificate could not be verified, which usually means traffic is being"
                    " inspected by a corporate appliance. Ask IT for the root certificate to install.")
        elif "getaddrinfo" in text or "Name or service" in text:
            hint = " The host name could not be resolved. Check the Jira site address and your VPN."
        if proxy_in_use():
            hint += f" (attempted through proxy {proxy_in_use()})"
        blocked = is_conn_problem(text)
        if blocked:
            mark_direct_blocked(host)         # stop retrying direct for this host
        # One retry clears a genuinely transient glitch
        if _attempt == 1 and blocked and not powershell_available():
            return jira_request(payload, _attempt=2)
        # Otherwise hand it to the OS network stack, which follows PAC scripts and can
        # authenticate to a corporate proxy as the logged-in user.
        if blocked and TRANSPORT == "auto" and powershell_available():
            try:
                status, body = request_via_powershell(url, method, auth_header, data)
                print("  (used the Windows network stack — direct connection was blocked)")
                return status, body
            except Exception as err2:
                hint += f" The Windows network stack was tried as a fallback and also failed: {err2}"
        return 502, {"error": f"Could not reach {host}: {text}.{hint}"}
    except json.JSONDecodeError:
        return 502, {"error": "Jira returned a response that was not JSON."}


class Handler(SimpleHTTPRequestHandler):
    def _cors(self):
        """Let the hosted page (GitHub Pages) talk to this bridge on your own machine."""
        origin = self.headers.get("Origin", "")
        if origin and origin_allowed(origin):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            # Chrome's Private Network Access preflight (public site -> localhost)
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Access-Control-Max-Age", "600")

    def _send_json(self, status, obj):
        payload = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self._cors()
        self.end_headers()
        self.wfile.write(payload)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        if self.path.split("?")[0] != "/api/jira":
            self._send_json(404, {"error": "Unknown endpoint."})
            return
        origin = self.headers.get("Origin", "")
        if origin and not origin_allowed(origin):
            self._send_json(403, {"error": f"Origin {origin} is not allowed to use this bridge. "
                                           "Set JIRA_BRIDGE_ORIGINS to add it."})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY:
            self._send_json(400, {"error": "Missing or oversized request body."})
            return
        try:
            payload = json.loads(self.rfile.read(length))
        except ValueError:
            self._send_json(400, {"error": "Request body was not valid JSON."})
            return

        status, body = jira_request(payload)
        # Report Jira's own status inside the envelope so fetch() always resolves
        self._send_json(200, {"status": status, "body": body})

    def do_GET(self):
        if self.path in ("/", ""):
            self.send_response(302)
            self.send_header("Location", "/" + PAGE)
            self.end_headers()
            return
        if self.path.split("?")[0] == "/api/health":
            self._send_json(200, {"ok": True, "bridge": "jira", "version": 1})
            return
        super().do_GET()

    def log_message(self, fmt, *args):
        msg = fmt % args
        if "/api/jira" in msg:
            msg = "POST /api/jira (Jira call proxied)"
        sys.stderr.write(f"  {msg}\n")


def main():
    root = Path(__file__).resolve().parent
    no_browser = "--no-browser" in sys.argv
    if not (root / PAGE).exists():
        print(f"Could not find {PAGE} next to this script ({root}).")
        print("Keep jira-bridge.py in the same folder as the HTML file.")
        input("Press Enter to close...")
        return 1

    url = f"http://localhost:{PORT}/{PAGE}"
    print()
    print(f"  Serving      {root}")
    print(f"  Open         {url}")
    print()
    print("  Google Cloud Console -> Authorized JavaScript origins, add both:")
    print(f"      http://localhost")
    print(f"      http://localhost:{PORT}")
    print()
    px = proxy_in_use()
    print(f"  Network proxy   {px if px else 'none detected (direct connection)'}")
    if TRANSPORT == "auto":
        print(f"  Transport       direct, falling back to the Windows network stack if blocked"
              f" ({'PowerShell found' if powershell_available() else 'PowerShell not found'})")
    else:
        print(f"  Transport       {TRANSPORT}")
    print()
    print("  Using the hosted copy (https://<user>.github.io/<repo>/)? Leave this window open and")
    print("  the hosted page will reach this bridge on its own for the Jira features.")
    print("  Custom domain?  set JIRA_BRIDGE_ORIGINS=https://your.domain  before starting.")
    print()
    print("  Jira calls are proxied through this window. Keep it open while you work.")
    print("  Press Ctrl+C to stop.")
    print()

    if not no_browser:
        try:
            import webbrowser
            webbrowser.open(url)
        except Exception:
            pass

    handler = partial(Handler, directory=str(root))
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    except OSError as err:
        print(f"Could not start on port {PORT}: {err}")
        print("Another program may already be using it. Close it and try again.")
        input("Press Enter to close...")
        return 1
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
