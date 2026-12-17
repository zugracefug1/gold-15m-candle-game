"""
fetch_data.py  v1.1.0
골드(XAUUSD) 1분봉 실제 데이터를 Dukascopy 공개 데이터피드에서 받아 parquet로 저장합니다.

- 출처: Dukascopy Bank 히스토리 데이터피드 (BID 기준 1분 캔들, 하루 단위 파일)
- 시간: UTC
- 거래가 없는 분(거래량 0, 시가=고가=저가=종가)은 빼고 저장합니다.
- 이미 받은 파일이 있으면 그대로 두고, 빠졌거나 덜 받은 날만 다시 받아 합칩니다.
- 사용법: python scripts/fetch_data.py --start 2026-06-01 --end 2026-12-16

변경 이력
- v1.1.0 (2026-12-17): 서버가 바쁠 때(503·시간 초과) 빠지는 날이 생겨, 동시 접속을 3개로 줄이고
                       최대 8번까지 점점 길게 기다리며 다시 시도. 빠진 날만 골라 받아 기존 파일과 합침.
- v1.0.0 (2026-12-17): 처음 작성
"""
import argparse
import datetime as dt
import lzma
import struct
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

URL = "https://datafeed.dukascopy.com/datafeed/XAUUSD/{y}/{m:02d}/{d:02d}/BID_candles_min_1.bi5"
PRICE_DIV = 1000.0  # XAUUSD 가격 소수점 3자리
REC = struct.Struct(">5if")  # 초, 시가, 종가, 저가, 고가, 거래량


def fetch_day(day: dt.date):
    url = URL.format(y=day.year, m=day.month - 1, d=day.day)  # 월은 0부터 시작
    for attempt in range(8):
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 404:
                return []
            r.raise_for_status()
            if not r.content:
                return []
            raw = lzma.decompress(r.content)
            base = dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc)
            rows = []
            for i in range(0, len(raw) - REC.size + 1, REC.size):
                s, o, c, lo, hi, v = REC.unpack_from(raw, i)
                rows.append((base + dt.timedelta(seconds=s), o / PRICE_DIV, hi / PRICE_DIV,
                             lo / PRICE_DIV, c / PRICE_DIV, v))
            return rows
        except Exception as e:  # 네트워크 일시 오류는 다시 시도
            print(f"{day} 재시도 {attempt + 1}: {e}")
            time.sleep(min(5 * (attempt + 1), 30))
    print(f"{day} 실패, 건너뜀")
    return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--out", default="data/xauusd_1m.parquet")
    a = ap.parse_args()
    start, end = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end)
    days = [start + dt.timedelta(n) for n in range((end - start).days + 1)]
    days = [d for d in days if d.weekday() != 5]  # 토요일은 시장 휴장
    old = None
    if Path(a.out).exists():
        old = pd.read_parquet(a.out)
        cnt = old.groupby(pd.to_datetime(old["time"], utc=True).dt.date).size()
        # 일요일(장 시작일)은 1~2시간만 있으니 그대로 두고, 평일은 1000개 미만이면 다시 받음
        have = {d for d, n in cnt.items() if n >= 1000 or (d.weekday() == 6 and n > 0)}
        days = [d for d in days if d not in have]
    print(f"받을 날: {len(days)}일")
    with ThreadPoolExecutor(3) as ex:
        chunks = list(ex.map(fetch_day, days))
    rows = [r for ch in chunks for r in ch]
    df = pd.DataFrame(rows, columns=["time", "open", "high", "low", "close", "volume"])
    if old is not None:
        old["time"] = pd.to_datetime(old["time"], utc=True)
        new_days = set(df["time"].dt.date) if len(df) else set()
        old = old[~old["time"].dt.date.isin(new_days)]
        df = pd.concat([old, df], ignore_index=True)
    df = df[~((df.volume <= 0) & (df.open == df.close) & (df.high == df.low))]
    df = df.drop_duplicates("time").sort_values("time").reset_index(drop=True)
    df[["open", "high", "low", "close"]] = df[["open", "high", "low", "close"]].round(3)
    df["volume"] = df["volume"].astype("float32")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(a.out, index=False, compression="zstd")
    print(df.describe())
    print(f"rows={len(df)}  {df.time.min()} ~ {df.time.max()}")
    Path(a.out).with_name("SOURCE.md").write_text(
        "# 데이터 출처\n\n"
        "- 종목: XAUUSD (금 현물, 달러 기준), BID 가격\n"
        "- 출처: Dukascopy Bank 공개 히스토리 데이터피드 (1분 캔들)\n"
        f"- 기간(UTC): {df.time.min()} ~ {df.time.max()}\n"
        f"- 1분봉 개수: {len(df):,}\n"
        f"- 받은 날: {dt.date.today()}\n"
        "- 거래가 없는 분은 제외했고, 5·15·30분봉은 앱에서 1분봉을 묶어 만듭니다.\n",
        encoding="utf-8")


if __name__ == "__main__":
    main()
