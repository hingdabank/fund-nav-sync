"""Fetch latest daily closing prices for ETFs and NAVs for off-exchange funds."""

import csv
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
import requests

BASE_DIR = Path(__file__).resolve().parent
FUNDS_FILE = BASE_DIR / "funds.csv"
NAV_CSV_FILE = BASE_DIR / "nav.csv"
NAV_JSON_FILE = BASE_DIR / "nav.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}
TIMEOUT = 15
BJT = timezone(timedelta(hours=8))


def _etf_market_prefix(code: str) -> str:
    """Return Tencent/Sina market prefix ('sh' or 'sz') for a 6-digit ETF code."""
    clean = code.strip().lower()
    if clean.startswith(("sh", "sz")):
        return clean
    if clean.startswith(("5", "6")):
        return f"sh{clean}"
    return f"sz{clean}"


def fetch_etf_price(code: str) -> dict:
    """Fetch latest ETF price and date from Tencent Finance (with Sina fallback)."""
    symbol = _etf_market_prefix(code)
    url = f"https://qt.gtimg.cn/q={symbol}"
    resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    resp.encoding = "gbk"
    resp.raise_for_status()

    match = re.search(r'"([^"]+)"', resp.text)
    if match:
        parts = match.group(1).split("~")
        if len(parts) > 32 and parts[3]:
            raw_time = parts[30]  # e.g. 20261127150000
            date_str = (
                f"{raw_time[0:4]}-{raw_time[4:6]}-{raw_time[6:8]}"
                if len(raw_time) >= 8
                else datetime.now(BJT).strftime("%Y-%m-%d")
            )
            return {
                "name": parts[1].strip(),
                "price": float(parts[3]),
                "date": date_str,
                "change_pct": float(parts[32]) if parts[32] else 0.0,
            }

    raise ValueError(f"Unexpected ETF response for {code}: {resp.text[:120]}")


def _fetch_fund_name(code: str) -> str:
    """Fetch off-exchange fund name from Eastmoney fundgz endpoint."""
    url = f"https://fundgz.1234567.com.cn/js/{code}.js"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        resp.raise_for_status()
        match = re.search(r"jsonpgz\((.*)\);", resp.text)
        if match:
            data = json.loads(match.group(1))
            if data.get("name"):
                return data["name"].strip()
    except Exception:
        pass
    return ""


def fetch_fund_nav(code: str) -> dict:
    """Fetch latest off-exchange fund unit NAV and date from Eastmoney."""
    url = "https://api.fund.eastmoney.com/f10/lsjz"
    params = {"fundCode": code, "pageIndex": 1, "pageSize": 1}
    headers = {**HEADERS, "Referer": "https://fundf10.eastmoney.com/"}
    resp = requests.get(url, params=params, headers=headers, timeout=TIMEOUT)
    resp.raise_for_status()

    payload = resp.json()
    records = (payload.get("Data") or {}).get("LSJZList") or []
    if not records:
        raise ValueError(f"No NAV records returned for fund {code}")

    latest = records[0]
    name = _fetch_fund_name(code)
    change_raw = latest.get("JZZZL")
    return {
        "name": name,
        "price": float(latest["DWJZ"]),
        "date": latest["FSRQ"],
        "change_pct": float(change_raw) if change_raw not in (None, "") else 0.0,
    }


def load_funds() -> list[dict]:
    """Read fund list from funds.csv."""
    with FUNDS_FILE.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = []
        for row in reader:
            code = (row.get("code") or "").strip()
            if not code:
                continue
            fund_type = (row.get("type") or "fund").strip().lower()
            note = (row.get("note") or "").strip()
            rows.append({"code": code, "type": fund_type, "note": note})
        return rows


def main() -> None:
    funds = load_funds()
    now_bjt = datetime.now(BJT).strftime("%Y-%m-%d %H:%M:%S")
    results = []
    errors = []

    for item in funds:
        code = item["code"]
        fund_type = item["type"]
        try:
            if fund_type == "etf":
                info = fetch_etf_price(code)
            else:
                info = fetch_fund_nav(code)

            results.append(
                {
                    "code": code,
                    "type": fund_type,
                    "name": info["name"] or item["note"],
                    "price": f"{info['price']:.4f}",
                    "change_pct": f"{info['change_pct']:.2f}%",
                    "date": info["date"],
                    "updated_at": now_bjt,
                }
            )
            print(f"[OK] {code} ({fund_type}): {info['name'] or item['note']} = {info['price']} @ {info['date']}")
        except Exception as exc:
            errors.append((code, str(exc)))
            print(f"[ERR] {code} ({fund_type}): {exc}")

    if not results:
        raise RuntimeError("All fund fetches failed; aborting file overwrite.")

    fieldnames = ["code", "type", "name", "price", "change_pct", "date", "updated_at"]
    with NAV_CSV_FILE.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    with NAV_JSON_FILE.open("w", encoding="utf-8") as f:
        json.dump(
            {"updated_at": now_bjt, "items": results},
            f,
            ensure_ascii=False,
            indent=2,
        )

    print(f"Done: {len(results)} succeeded, {len(errors)} failed.")


if __name__ == "__main__":
    main()
