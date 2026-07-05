#!/usr/bin/env python3
# Copyright (c) 2026 Ziran Feng / yydhYYDH. All rights reserved.
"""
Resilient market quote helper for A-share/HK-stock research.

Default flow:
1. A-shares: Eastmoney batched quote with retry and small batches.
2. Failed symbols and HK stocks: Tencent quote fallback.
3. Optional Tencent daily kline fetch to compute 5/20/60-day returns.

Examples:
    python3 scripts/market_quote.py 603662 688507 688787 06651.HK
    python3 scripts/market_quote.py --json --provider tencent sh603662 hk06651
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


CACHE_DIR = Path("/tmp/market_quote_cache")
DEFAULT_FIELDS = ",".join(
    [
        "f12",
        "f14",
        "f2",
        "f3",
        "f4",
        "f5",
        "f6",
        "f7",
        "f8",
        "f9",
        "f10",
        "f15",
        "f16",
        "f20",
        "f21",
        "f23",
        "f24",
        "f25",
        "f62",
    ]
)


@dataclass(frozen=True)
class Symbol:
    raw: str
    code: str
    market: str
    tencent: str
    eastmoney: str | None


@dataclass
class Quote:
    symbol: Symbol
    name: str | None = None
    price: float | None = None
    change: float | None = None
    pct: float | None = None
    high: float | None = None
    low: float | None = None
    amount: float | None = None
    turnover: float | None = None
    pe: float | None = None
    total_mcap: float | None = None
    float_mcap: float | None = None
    pb: float | None = None
    r5: float | None = None
    r20: float | None = None
    r60: float | None = None
    drawdown_10d: float | None = None
    trade_time: str | None = None
    source: str = ""
    error: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.symbol.code,
            "market": self.symbol.market,
            "symbol": self.symbol.tencent,
            "name": self.name,
            "price": self.price,
            "change": self.change,
            "pct": self.pct,
            "high": self.high,
            "low": self.low,
            "amount": self.amount,
            "turnover": self.turnover,
            "pe": self.pe,
            "total_mcap": self.total_mcap,
            "float_mcap": self.float_mcap,
            "pb": self.pb,
            "r5": self.r5,
            "r20": self.r20,
            "r60": self.r60,
            "drawdown_10d": self.drawdown_10d,
            "trade_time": self.trade_time,
            "source": self.source,
            "error": self.error,
            "extra": self.extra,
        }


def normalize_symbol(raw: str) -> Symbol:
    token = raw.strip()
    lowered = token.lower()
    compact = re.sub(r"[^0-9a-z.]", "", lowered)

    if compact.startswith("hk"):
        code = compact[2:].zfill(5)
        return Symbol(raw=raw, code=code, market="HK", tencent=f"hk{code}", eastmoney=None)
    if compact.endswith(".hk"):
        code = compact[:-3].zfill(5)
        return Symbol(raw=raw, code=code, market="HK", tencent=f"hk{code}", eastmoney=None)
    if re.fullmatch(r"\d{5}", compact):
        code = compact.zfill(5)
        return Symbol(raw=raw, code=code, market="HK", tencent=f"hk{code}", eastmoney=None)

    if compact.startswith("sh"):
        code = compact[2:]
        return Symbol(raw=raw, code=code, market="SH", tencent=f"sh{code}", eastmoney=f"1.{code}")
    if compact.startswith("sz"):
        code = compact[2:]
        return Symbol(raw=raw, code=code, market="SZ", tencent=f"sz{code}", eastmoney=f"0.{code}")
    if compact.endswith(".sh"):
        code = compact[:-3]
        return Symbol(raw=raw, code=code, market="SH", tencent=f"sh{code}", eastmoney=f"1.{code}")
    if compact.endswith(".sz"):
        code = compact[:-3]
        return Symbol(raw=raw, code=code, market="SZ", tencent=f"sz{code}", eastmoney=f"0.{code}")

    if re.fullmatch(r"\d{6}", compact):
        market = "SH" if compact.startswith(("5", "6", "9")) else "SZ"
        prefix = "sh" if market == "SH" else "sz"
        em_market = "1" if market == "SH" else "0"
        return Symbol(raw=raw, code=compact, market=market, tencent=f"{prefix}{compact}", eastmoney=f"{em_market}.{compact}")

    raise ValueError(f"Unsupported symbol: {raw}")


def chunked(items: list[Any], size: int) -> list[list[Any]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def cache_path(url: str) -> Path:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return CACHE_DIR / f"{digest}.cache"


def build_opener(use_env_proxy: bool) -> urllib.request.OpenerDirector:
    if use_env_proxy:
        return urllib.request.build_opener()
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_get(
    url: str,
    *,
    retries: int,
    timeout: float,
    ttl: int,
    use_env_proxy: bool,
    headers: dict[str, str] | None = None,
) -> bytes:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = cache_path(url)
    if ttl > 0 and path.exists() and time.time() - path.stat().st_mtime <= ttl:
        return path.read_bytes()

    opener = build_opener(use_env_proxy)
    headers = headers or {}
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with opener.open(req, timeout=timeout) as resp:
                body = resp.read()
            if not body:
                raise RuntimeError("empty response")
            if body.lstrip().startswith(b"<html") or b"502 Bad Gateway" in body[:512]:
                raise RuntimeError("html/502 response")
            path.write_bytes(body)
            return body
        except (urllib.error.URLError, TimeoutError, RuntimeError, OSError) as exc:
            last_error = exc
            if attempt >= retries:
                break
            delay = min(0.4 * (2**attempt), 3.0) + random.uniform(0, 0.15)
            time.sleep(delay)
    raise RuntimeError(str(last_error) if last_error else "request failed")


def as_float(value: Any) -> float | None:
    if value in (None, "", "-", "--"):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number):
        return None
    return number


def eastmoney_url(symbols: list[Symbol]) -> str:
    params = {
        "fltt": "2",
        "invt": "2",
        "fields": DEFAULT_FIELDS,
        "secids": ",".join(sym.eastmoney or "" for sym in symbols),
    }
    return "https://push2.eastmoney.com/api/qt/ulist.np/get?" + urllib.parse.urlencode(params)


def fetch_eastmoney_batch(
    symbols: list[Symbol],
    *,
    retries: int,
    timeout: float,
    ttl: int,
    use_env_proxy: bool,
) -> dict[str, Quote]:
    if not symbols:
        return {}
    body = http_get(
        eastmoney_url(symbols),
        retries=retries,
        timeout=timeout,
        ttl=ttl,
        use_env_proxy=use_env_proxy,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Referer": "https://quote.eastmoney.com/",
            "Accept": "application/json,text/plain,*/*",
        },
    )
    data = json.loads(body.decode("utf-8"))
    if data.get("rc") != 0:
        raise RuntimeError(f"eastmoney rc={data.get('rc')}")
    rows = (data.get("data") or {}).get("diff") or []
    by_code = {sym.code: sym for sym in symbols}
    results: dict[str, Quote] = {}
    for row in rows:
        code = str(row.get("f12") or "")
        sym = by_code.get(code)
        if not sym:
            continue
        results[sym.tencent] = Quote(
            symbol=sym,
            name=row.get("f14"),
            price=as_float(row.get("f2")),
            pct=as_float(row.get("f3")),
            change=as_float(row.get("f4")),
            amount=as_float(row.get("f6")),
            high=as_float(row.get("f15")),
            low=as_float(row.get("f16")),
            turnover=as_float(row.get("f8")),
            pe=as_float(row.get("f9")),
            total_mcap=as_float(row.get("f20")),
            float_mcap=as_float(row.get("f21")),
            pb=as_float(row.get("f23")),
            r60=as_float(row.get("f24")),
            extra={"volume": as_float(row.get("f5")), "volume_ratio": as_float(row.get("f10")), "main_net_inflow": as_float(row.get("f62"))},
            source="eastmoney",
        )
    return results


def fetch_eastmoney_resilient(
    symbols: list[Symbol],
    *,
    batch_size: int,
    retries: int,
    timeout: float,
    ttl: int,
    use_env_proxy: bool,
) -> tuple[dict[str, Quote], dict[str, str]]:
    results: dict[str, Quote] = {}
    errors: dict[str, str] = {}
    for batch in chunked([sym for sym in symbols if sym.eastmoney], max(1, batch_size)):
        try:
            results.update(
                fetch_eastmoney_batch(
                    batch,
                    retries=retries,
                    timeout=timeout,
                    ttl=ttl,
                    use_env_proxy=use_env_proxy,
                )
            )
            continue
        except Exception as exc:
            batch_error = str(exc)
        if len(batch) > 1:
            for sym in batch:
                try:
                    results.update(
                        fetch_eastmoney_batch(
                            [sym],
                            retries=retries,
                            timeout=timeout,
                            ttl=ttl,
                            use_env_proxy=use_env_proxy,
                        )
                    )
                except Exception as exc:
                    errors[sym.tencent] = str(exc)
        else:
            errors[batch[0].tencent] = batch_error
    return results, errors


def tencent_url(symbols: list[Symbol]) -> str:
    return "https://qt.gtimg.cn/q=" + ",".join(sym.tencent for sym in symbols)


def decode_tencent(body: bytes) -> str:
    for enc in ("gb18030", "utf-8"):
        try:
            return body.decode(enc)
        except UnicodeDecodeError:
            continue
    return body.decode("utf-8", errors="replace")


def parse_tencent_symbol(name: str, payload: str, by_tencent: dict[str, Symbol]) -> Quote | None:
    key = name.replace("v_", "")
    sym = by_tencent.get(key)
    if not sym:
        return None
    parts = payload.split("~")
    if len(parts) < 38 or not parts[2]:
        return Quote(symbol=sym, source="tencent", error="no quote data")

    amount = None
    if len(parts) > 35 and "/" in parts[35]:
        amount_parts = parts[35].split("/")
        if len(amount_parts) >= 3:
            amount = as_float(amount_parts[2])
    if amount is None:
        amount = as_float(parts[37])

    quote = Quote(
        symbol=sym,
        name=parts[1] or None,
        price=as_float(parts[3]),
        change=as_float(parts[31]) if len(parts) > 31 else None,
        pct=as_float(parts[32]) if len(parts) > 32 else None,
        high=as_float(parts[33]) if len(parts) > 33 else None,
        low=as_float(parts[34]) if len(parts) > 34 else None,
        amount=amount,
        turnover=as_float(parts[38]) if len(parts) > 38 else None,
        total_mcap=as_float(parts[44]) * 100_000_000 if len(parts) > 44 and as_float(parts[44]) is not None else None,
        float_mcap=as_float(parts[45]) * 100_000_000 if len(parts) > 45 and as_float(parts[45]) is not None else None,
        pe=as_float(parts[52]) if len(parts) > 52 else None,
        source="tencent",
        trade_time=parts[30] if len(parts) > 30 else None,
    )
    if sym.market == "HK" and len(parts) > 60:
        quote.extra["english_name"] = parts[46] if len(parts) > 46 else None
    return quote


def fetch_tencent(
    symbols: list[Symbol],
    *,
    retries: int,
    timeout: float,
    ttl: int,
    use_env_proxy: bool,
) -> dict[str, Quote]:
    if not symbols:
        return {}
    body = http_get(
        tencent_url(symbols),
        retries=retries,
        timeout=timeout,
        ttl=ttl,
        use_env_proxy=use_env_proxy,
        headers={"User-Agent": "Mozilla/5.0", "Referer": "https://gu.qq.com/"},
    )
    text = decode_tencent(body)
    by_tencent = {sym.tencent: sym for sym in symbols}
    results: dict[str, Quote] = {}
    for match in re.finditer(r'(v_[a-z]{2}\d+)="([^"]*)";', text):
        quote = parse_tencent_symbol(match.group(1), match.group(2), by_tencent)
        if quote:
            results[quote.symbol.tencent] = quote
    return results


def kline_url(sym: Symbol, limit: int) -> str:
    params = f"{sym.tencent},day,,,{limit},qfq"
    return "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?" + urllib.parse.urlencode({"param": params})


def fetch_kline_metrics(
    sym: Symbol,
    *,
    limit: int,
    retries: int,
    timeout: float,
    ttl: int,
    use_env_proxy: bool,
) -> dict[str, float | str | None]:
    body = http_get(
        kline_url(sym, limit),
        retries=retries,
        timeout=timeout,
        ttl=ttl,
        use_env_proxy=use_env_proxy,
        headers={"User-Agent": "Mozilla/5.0", "Referer": "https://gu.qq.com/"},
    )
    data = json.loads(body.decode("utf-8"))
    payload = (data.get("data") or {}).get(sym.tencent) or {}
    rows = payload.get("qfqday") or payload.get("day") or []
    parsed = []
    for row in rows:
        if len(row) < 5:
            continue
        parsed.append(
            {
                "date": row[0],
                "open": as_float(row[1]),
                "close": as_float(row[2]),
                "high": as_float(row[3]),
                "low": as_float(row[4]),
                "volume": as_float(row[5]) if len(row) > 5 else None,
            }
        )
    if not parsed:
        return {}
    last = parsed[-1]
    close = last["close"]

    def ret(days: int) -> float | None:
        if close is None or len(parsed) <= days or parsed[-1 - days]["close"] in (None, 0):
            return None
        base = parsed[-1 - days]["close"]
        return (close / base - 1) * 100

    highs = [row["high"] for row in parsed[-10:] if row["high"] is not None]
    drawdown = None
    if close is not None and highs:
        drawdown = (close / max(highs) - 1) * 100
    return {"date": last["date"], "r5": ret(5), "r20": ret(20), "r60": ret(60), "drawdown_10d": drawdown}


def enrich_kline(
    quotes: dict[str, Quote],
    *,
    limit: int,
    retries: int,
    timeout: float,
    ttl: int,
    use_env_proxy: bool,
) -> None:
    for quote in quotes.values():
        try:
            metrics = fetch_kline_metrics(
                quote.symbol,
                limit=limit,
                retries=retries,
                timeout=timeout,
                ttl=ttl,
                use_env_proxy=use_env_proxy,
            )
        except Exception as exc:
            quote.extra["kline_error"] = str(exc)
            continue
        quote.r5 = metrics.get("r5")  # type: ignore[assignment]
        quote.r20 = metrics.get("r20")  # type: ignore[assignment]
        quote.r60 = metrics.get("r60")  # type: ignore[assignment]
        quote.drawdown_10d = metrics.get("drawdown_10d")  # type: ignore[assignment]
        quote.extra["kline_date"] = metrics.get("date")


def fetch_quotes(args: argparse.Namespace, symbols: list[Symbol]) -> list[Quote]:
    results: dict[str, Quote] = {}
    em_errors: dict[str, str] = {}

    if args.provider in ("auto", "eastmoney"):
        em_symbols = [sym for sym in symbols if sym.eastmoney]
        em_results, em_errors = fetch_eastmoney_resilient(
            em_symbols,
            batch_size=args.batch_size,
            retries=args.retries,
            timeout=args.timeout,
            ttl=args.ttl,
            use_env_proxy=args.use_env_proxy,
        )
        results.update(em_results)

    missing = [sym for sym in symbols if sym.tencent not in results]
    if args.provider in ("auto", "tencent") and missing:
        for batch in chunked(missing, max(1, args.batch_size)):
            try:
                results.update(
                    fetch_tencent(
                        batch,
                        retries=args.retries,
                        timeout=args.timeout,
                        ttl=args.ttl,
                        use_env_proxy=args.use_env_proxy,
                    )
                )
            except Exception as exc:
                for sym in batch:
                    results[sym.tencent] = Quote(
                        symbol=sym,
                        source="tencent",
                        error=f"{exc}; eastmoney={em_errors.get(sym.tencent)}",
                    )

    for sym in symbols:
        if sym.tencent not in results:
            results[sym.tencent] = Quote(symbol=sym, source=args.provider, error=em_errors.get(sym.tencent, "no data"))

    if not args.no_kline:
        enrich_kline(
            results,
            limit=args.kline_limit,
            retries=max(1, args.retries - 1),
            timeout=args.timeout,
            ttl=args.ttl,
            use_env_proxy=args.use_env_proxy,
        )

    return [results[sym.tencent] for sym in symbols]


def fmt_number(value: float | None, digits: int = 2, unit: str = "") -> str:
    if value is None:
        return "-"
    return f"{value:.{digits}f}{unit}"


def fmt_amount(value: float | None) -> str:
    if value is None:
        return "-"
    return f"{value / 100_000_000:.2f}亿"


def print_table(quotes: list[Quote]) -> None:
    rows = []
    for q in quotes:
        rows.append(
            [
                q.symbol.tencent,
                q.name or "-",
                fmt_number(q.price),
                fmt_number(q.pct, unit="%"),
                fmt_amount(q.amount),
                fmt_number(q.turnover, unit="%"),
                fmt_number(q.r5, unit="%"),
                fmt_number(q.r20, unit="%"),
                fmt_number(q.r60, unit="%"),
                fmt_number(q.drawdown_10d, unit="%"),
                q.source,
                q.error or "",
            ]
        )
    headers = ["symbol", "name", "price", "pct", "amount", "turn", "5d", "20d", "60d", "dd10", "src", "error"]
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
    print("  ".join(h.ljust(widths[i]) for i, h in enumerate(headers)))
    print("  ".join("-" * widths[i] for i in range(len(headers))))
    for row in rows:
        print("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)))


def print_csv(quotes: list[Quote]) -> None:
    writer = csv.DictWriter(sys.stdout, fieldnames=list(quotes[0].to_dict().keys()) if quotes else [])
    writer.writeheader()
    for quote in quotes:
        writer.writerow(quote.to_dict())


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch resilient A/H market quotes with Eastmoney retry and Tencent fallback.")
    parser.add_argument("codes", nargs="+", help="Stock codes, e.g. 603662 688507 sh688787 06651.HK hk06651")
    parser.add_argument("--provider", choices=["auto", "eastmoney", "tencent"], default="auto")
    parser.add_argument("--batch-size", type=int, default=8, help="Eastmoney/Tencent symbols per request")
    parser.add_argument("--retries", type=int, default=4)
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument("--ttl", type=int, default=45, help="Cache TTL seconds; 0 disables cache reads")
    parser.add_argument("--no-kline", action="store_true", help="Skip daily kline enrichment")
    parser.add_argument("--kline-limit", type=int, default=90)
    parser.add_argument("--use-env-proxy", action="store_true", help="Use HTTPS_PROXY/HTTP_PROXY from the environment")
    parser.add_argument("--json", action="store_true", help="Print JSON")
    parser.add_argument("--csv", action="store_true", help="Print CSV")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        symbols = [normalize_symbol(code) for code in args.codes]
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    try:
        quotes = fetch_quotes(args, symbols)
    except Exception as exc:
        print(f"quote fetch failed: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps([quote.to_dict() for quote in quotes], ensure_ascii=False, indent=2))
    elif args.csv:
        print_csv(quotes)
    else:
        print_table(quotes)
    return 0 if all(not quote.error for quote in quotes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
