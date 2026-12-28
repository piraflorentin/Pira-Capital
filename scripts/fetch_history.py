"""Fetch daily history for all 500 ETF tickers from public market-data APIs and
store compact per-ETF snapshots in data/history/<T>.json.

Run:  python3 scripts/fetch_history.py [--limit N]
Daily: .github/workflows/refresh.yml runs this every weekday after US close.
"""
import json, os, sys, time, urllib.request, urllib.parse, datetime, calendar

UA = {"User-Agent": "Mozilla/5.0",
      "Accept": "application/json"}
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HIST = os.path.join(BASE, "data", "history")
os.makedirs(HIST, exist_ok=True)
FROM = (datetime.date.today() - datetime.timedelta(days=6 * 365)).isoformat()


def get(url, tries=1, timeout=12):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except Exception as e:
            if i + 1 < tries:
                time.sleep(2 + 2 * i)
    return None


def fetch(ticker):
    # Yahoo's public chart endpoint is used first because Nasdaq's endpoint
    # can become unreachable from GitHub-hosted runners. It returns the same
    # daily close/volume facts without a key and avoids a six-hour timeout.
    start = calendar.timegm((datetime.date.today() - datetime.timedelta(days=6 * 365)).timetuple())
    end = calendar.timegm((datetime.date.today() + datetime.timedelta(days=1)).timetuple())
    yurl = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}"
            f"?period1={start}&period2={end}&interval=1d&events=history")
    y = get(yurl)
    try:
        result = y["chart"]["result"][0]
        stamps = result["timestamp"]
        quote = result["indicators"]["quote"][0]
        rows = []
        for ts, close, volume in zip(stamps, quote["close"], quote["volume"]):
            if close is None:
                continue
            date = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%m/%d/%Y")
            rows.append({"date": date, "close": str(close), "volume": str(volume or 0)})
        if rows:
            return rows
    except (KeyError, IndexError, TypeError, ValueError):
        pass

    # Keep Nasdaq as a secondary source when it is available again.
    for asset in ("etf", "stocks"):
        url = (f"https://api.nasdaq.com/api/quote/{ticker}/historical"
               f"?assetclass={asset}&fromdate={FROM}&limit=9999")
        j = get(url, tries=1, timeout=12)
        try:
            rows = j["data"]["tradesTable"]["rows"]
            if rows:
                return rows
        except Exception:
            continue
    return []


def snapshot(ticker, rows):
    """Normalize either provider to oldest-first sessions for the charts."""
    parsed = []
    for row in rows:
        try:
            day = datetime.datetime.strptime(row["date"], "%m/%d/%Y").date()
            close = float(row["close"].replace("$", "").replace(",", ""))
            volume = row["volume"].replace(",", "")
            if close > 0:
                parsed.append((day, row["date"], str(close), volume))
        except (KeyError, ValueError, TypeError, AttributeError):
            continue
    parsed.sort(key=lambda r: r[0])
    if not parsed:
        return None
    return {"t": ticker, "asof": parsed[-1][1],
            "rows": [[date, close, volume] for _, date, close, volume in parsed]}


def main():
    tickers = [l.strip() for l in open(os.path.join(BASE, "data", "tickers.txt")) if l.strip()]
    if "--limit" in sys.argv:
        tickers = tickers[:int(sys.argv[sys.argv.index("--limit") + 1])]
    ok, failed = [], []
    for i, t in enumerate(tickers):
        fp = os.path.join(HIST, f"{t}.json")
        rows = fetch(t)
        out = snapshot(t, rows)
        if out:
            with open(fp, "w") as f:
                json.dump(out, f)
            ok.append(t)
        else:
            failed.append(t)
        if (i + 1) % 25 == 0:
            print(f"[{i+1}/{len(tickers)}] ok={len(ok)} failed={len(failed)}", flush=True)
        time.sleep(0.4)
    if not ok:
        raise RuntimeError("No ETF history was retrieved; leaving the last successful snapshots in place")
    json.dump({"asof": datetime.date.today().isoformat(), "ok": ok, "failed": failed,
               "count": len(ok)}, open(os.path.join(HIST, "meta.json"), "w"))
    print(f"DONE ok={len(ok)} failed={failed}")


if __name__ == "__main__":
    main()
