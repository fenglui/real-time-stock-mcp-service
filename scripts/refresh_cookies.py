"""从 GeminiBrowser 抓取东财/雪球 Cookie 并写入源码目录 .env。

调试端口不在时自动带 --remote-debugging-port 重启浏览器（会关掉当前窗口，
用 --restore-last-session 恢复标签页）。已登录的 Cookie 存在浏览器 Profile 里，
所以抓取到的是最新的一份。

用法：
    python scripts/refresh_cookies.py            # 抓取 + 校验 + 写 .env
    python scripts/refresh_cookies.py --dry-run  # 只抓取校验，不写文件
    python scripts/refresh_cookies.py --port 9222 --no-restart
"""

import argparse
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

BROWSER_EXE = Path(r"D:\Program Files\GeminiBrowser\GeminiBrowser.exe")
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/149.0.0.0 Safari/537.36 Edg/149.0.0.0"
)

SITES = {
    "EASTMONEY_COOKIE": {
        "url": "https://www.eastmoney.com/",
        "domain": "eastmoney.com",
        "verify": (
            "https://push2.eastmoney.com/api/qt/stock/get",
            {"secid": "1.600519", "fields": "f43,f57,f58"},
        ),
    },
    "XUEQIU_COOKIE": {
        "url": "https://xueqiu.com/",
        "domain": "xueqiu.com",
        "verify": (
            "https://stock.xueqiu.com/v5/stock/quote.json",
            {"symbol": "SH600519", "extend": "detail"},
        ),
    },
}


def collect_cookies(ctx, domain: str) -> list[dict]:
    """取该域名下的全部 Cookie，同名时更具体的域名覆盖泛域名。"""
    matched = [c for c in ctx.cookies() if c["domain"].lstrip(".").endswith(domain)]
    return sorted(matched, key=lambda c: len(c["domain"]))


def to_header(cookies: list[dict]) -> str:
    jar: dict[str, str] = {}
    for c in cookies:
        jar[c["name"]] = c["value"]
    return "; ".join(f"{name}={value}" for name, value in jar.items())


def verify(url: str, params: dict, header: str) -> bool:
    """用抓到的 Cookie 打一次真实接口，确认可用。"""
    resp = requests.get(
        url,
        params=params,
        headers={"Cookie": header, "User-Agent": USER_AGENT, "Referer": "https://xueqiu.com/"},
        timeout=15,
    )
    if not resp.ok:
        print(f"    校验失败：HTTP {resp.status_code}", file=sys.stderr)
        return False
    try:
        return bool(resp.json().get("data"))
    except ValueError:
        print("    校验失败：响应不是 JSON", file=sys.stderr)
        return False


def browser_up(port: int) -> bool:
    try:
        requests.get(f"http://127.0.0.1:{port}/json/version", timeout=2)
        return True
    except requests.RequestException:
        return False


def start_browser(port: int, wait: float = 25.0) -> bool:
    """杀掉旧窗口后带调试端口重开。端口只在启动后约 80 秒内可连，所以要尽快连上去。"""
    print(f"调试端口 {port} 未监听，重启 GeminiBrowser（会关闭当前窗口并恢复标签页）…", file=sys.stderr)
    subprocess.run(["taskkill", "/F", "/IM", BROWSER_EXE.name], capture_output=True)
    time.sleep(2)
    subprocess.Popen([str(BROWSER_EXE), f"--remote-debugging-port={port}", "--restore-last-session"])
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        time.sleep(1)
        if browser_up(port):
            return True
    return False


def write_env(values: dict[str, str]) -> None:
    """就地更新 .env 中的键，保留其它行。"""
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    seen: set[str] = set()
    out: list[str] = []
    for line in lines:
        key = line.split("=", 1)[0].strip()
        if "=" in line and key in values:
            out.append(f"{key}={values[key]}")
            seen.add(key)
        else:
            out.append(line)
    out.extend(f"{key}={value}" for key, value in values.items() if key not in seen)
    ENV_FILE.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"已写入 {ENV_FILE}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default=9222, type=int)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-restart", action="store_true", help="端口不在时不去重启浏览器")
    args = parser.parse_args()

    endpoint = f"http://127.0.0.1:{args.port}"
    if not browser_up(args.port):
        if args.no_restart:
            print(f"调试端口 {args.port} 未监听，且指定了 --no-restart。", file=sys.stderr)
            return 2
        if not start_browser(args.port):
            print(f"重启后仍连不上 {endpoint}，放弃。", file=sys.stderr)
            return 2
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(endpoint, timeout=15000)
            ctx = browser.contexts[0]
            headers: dict[str, str] = {}
            failed = False
            for env_key, site in SITES.items():
                page = ctx.new_page()
                try:
                    page.goto(site["url"], wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_timeout(1500)  # 给前端补发 Cookie 留点时间
                except Exception as exc:
                    print(f"{env_key}: 打开 {site['url']} 失败：{exc}", file=sys.stderr)
                    failed = True
                    continue
                finally:
                    page.close()

                cookies = collect_cookies(ctx, site["domain"])
                header = to_header(cookies)
                headers[env_key] = header
                print(f"{env_key}: {len(cookies)} 个 Cookie，{len(header)} 字符")
                if not cookies:
                    failed = True
                    continue
                verify_url, params = site["verify"]
                if not verify(verify_url, params, header):
                    failed = True
    except Exception as exc:
        print(f"连接浏览器失败（{endpoint}）：{exc}", file=sys.stderr)
        return 2

    if failed:
        print("有站点抓取或校验失败，未写 .env。", file=sys.stderr)
        return 1
    if args.dry_run:
        print("dry-run：不写文件。")
        return 0
    write_env(headers)
    print(f"完成：{datetime.now(timezone.utc).isoformat(timespec='seconds')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
