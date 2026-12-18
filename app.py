"""
골드 15분봉 맞히기  (Gold 15m Candle Game)
버전: v1.3.0  (2026-12-18)

[현재 기능]
- 화면은 frontend/index.html (화면 1.3.0) 이 Streamlit 컴포넌트로 뜹니다. review 앱 연습 화면의 틀에
  배치 C(큰 차트 하나 + 15/30/5/1분 탭)와 프로 디자인을 입혔고, 차트는 mdchart.js 1.07
  (review 앱 1.06 + 문제 봉 띠 · 유령 캔들 · 색 설정) 입니다. MT5 와 같은 이평 10개 · 스토캐스틱 3개.
- 골드(XAUUSD) 실제 1분봉(Dukascopy, BID)으로 문제를 만듭니다. 5·15·30분봉은 1분봉을 묶어서 만듭니다.
- 한 묶음 = 무작위 날짜 8일치 1분봉 + 그 앞 15분봉 25일치·5분봉 5일치(이평용).
  문제는 그 8일 중 마지막 5일에서 7가지 모양마다 2개씩 14문제 (너무 작은 봉·빠진 분이 많은 봉은 뺌).
- 화면이 새 묶음을 달라고 할 때 시간대(아시아·런던·뉴욕, 한국 시간)와 오답·별표 문제 시각을 함께 보냅니다.
  시간대를 고르면 그 시간대 봉으로만 문제를 내고, 오답 노트면 그 시각들이 가장 많이 들어가는 기간을 골라
  그 문제들을 다시 냅니다.
- 진행 중 모드(기본): 15분봉이 남은 시점에서 마감 모양 맞히기 / 다음 봉 모드: 새 15분봉 모양 맞히기.
- 모양 고르기 · 확신 50/70/90% · 차트를 눌러 종가 찍기 → 확정 → 끝까지 재생 → 결과(판정 근거 막대) →
  📊 기록(기준 비교 · 확신 보정 · 약점 지도 · 오답 노트). 점수·기록은 휴대폰(브라우저)에 저장.

[모양 판정 기준]  몸통=|종가-시가|, 길이=고가-저가, 평균 길이=직전 15분봉 20개의 평균 길이
 1) 도지: 몸통이 길이의 15% 이하
 2) 윗꼬리 긴 봉: 윗꼬리가 길이의 50% 이상이고 아랫꼬리의 2배 이상
 3) 아랫꼬리 긴 봉: 아랫꼬리가 길이의 50% 이상이고 윗꼬리의 2배 이상
 4) 장대 양봉/음봉: 몸통이 길이의 65% 이상이고 길이가 평균 길이의 1.2배 이상
 5) 나머지는 방향에 따라 양봉/음봉
 (위에서부터 먼저 맞는 것 하나로 정합니다)

[변경 이력]
- v1.3.0 (2026-12-18): 개선안 15개 반영 (시안 v7, 배치 C · 프로 디자인). 유령 캔들, 남은 시간 원형 게이지, 판정 근거 막대,
                       진동·번쩍임, 고른 버튼 강조, 두 번 눌러 확정, 결과 다음 버튼 고정, 시간대·남은 시간 고르기,
                       오답 노트(서버가 그 문제들로 묶음을 만듦), 확신 50/70/90%(💎 대신), 약점 지도, 기준 비교,
                       타임어택 20초, 종가 찍기 보너스. make_batch 에 시간대·오답 조건 추가.
- v1.2.0 (2026-12-18): 화면을 review 앱 연습 화면 방식으로 새로 만듦 (시안 v6). MT5 모양 차트(이평·스토캐스틱),
                       15분봉+30분봉+1분봉+5분봉 한 화면, 진행 중인 15분봉 마감 맞히기(기본), 모양 버튼에 캔들 그림,
                       확정 후 재생·끝까지 보기·review 식 결과 화면. 이전 plotly 화면·도전 모드·상황 칩·복기 그래프는 뺌.
- v1.1.0 (2026-12-17): 도전 10문제 모드와 등급, 확신 걸기, 상황 칩, 복기 막대그래프(같은 상황의 모양 비율),
                       자주 헷갈린 짝, 금색 디자인. 모든 15분봉 모양을 미리 계산해 문제를 빠르게 냄.
- v1.0.0 (2026-12-17): 첫 버전. 실제 골드 데이터, 7가지 모양 맞히기, 점수·연속 정답·기록, 시간대 고르기.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

APP_VERSION = "v1.3.0"
ROOT = Path(__file__).parent
DATA_PATH = ROOT / "data" / "xauusd_1m.parquet"
KST_SEC = 9 * 3600
SHAPES = ["장대 양봉", "양봉", "도지", "윗꼬리 긴 봉", "아랫꼬리 긴 봉", "음봉", "장대 음봉"]
PER_SHAPE = 2          # 묶음 하나 = 모양마다 2문제 = 14문제
M1_DAYS = 8            # 1분봉으로 보내는 기간 (5·15·30분봉도 이걸로 만듦)
Q_DAYS = 5             # 문제는 이 기간 맨 뒤 5일 안에서 고름
H15_DAYS = 25          # 그 앞 15분봉 (이평 240 용)
H5_DAYS = 5            # 그 앞 5분봉
SESS_H = {"asia": (8, 16), "lon": (16, 21), "ny": (21, 26)}   # 한국 시간 (뉴욕은 다음 날 02시까지)

st.set_page_config(page_title="골드 15분봉 맞히기", page_icon="🥇", layout="centered")
game = components.declare_component("gold15", path=str(ROOT / "frontend"))


def classify(o, h, l, c, avg_rng) -> str:
    rng = max(h - l, 1e-9)
    body = abs(c - o)
    up = h - max(o, c)
    dn = min(o, c) - l
    if body <= 0.15 * rng:
        return "도지"
    if up >= 0.5 * rng and up >= 2 * dn:
        return "윗꼬리 긴 봉"
    if dn >= 0.5 * rng and dn >= 2 * up:
        return "아랫꼬리 긴 봉"
    if body >= 0.65 * rng and rng >= 1.2 * avg_rng:
        return "장대 양봉" if c > o else "장대 음봉"
    return "양봉" if c > o else "음봉"


@st.cache_data(show_spinner=False)
def load_data() -> pd.DataFrame:
    df = pd.read_parquet(DATA_PATH)
    df["time"] = pd.to_datetime(df["time"], utc=True)
    return df.set_index("time").sort_index()


def resample(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    out = df.resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    return out.dropna(subset=["open"])


def encode(df: pd.DataFrame) -> list:
    """[분 차이, 시가-앞종가, 고가-시가, 시가-저가, 종가-시가, 거래량] (가격은 ×100 정수, 시각은 한국 시간을 UTC처럼)"""
    rows, pt, pc = [], None, 0
    for x in df.itertuples():
        t = int(x.Index.value // 10**9) + KST_SEC
        o, h, l, c = (round(v * 100) for v in (x.open, x.high, x.low, x.close))
        rows.append([(t - pt) // 60 if pt else t // 60, o - pc, h - o, o - l, c - o, max(1, round(x.volume * 10000))])
        pt, pc = t, c
    return rows


def in_sess(idx: pd.DatetimeIndex, sess: str):
    """한국 시간 기준 시간대 안의 봉인지"""
    if sess not in SESS_H:
        return [True] * len(idx)
    a, b = SESS_H[sess]
    h = (idx + pd.Timedelta(hours=9)).hour
    return [(a <= x < b) or (a <= x + 24 < b) for x in h]


@st.cache_data(show_spinner=False, max_entries=8)
def make_batch(seed: int, sess: str = "all", wrong: tuple = ()) -> dict:
    d = load_data()
    rnd = random.Random(seed)
    first = d.index[0].normalize() + pd.Timedelta(days=H15_DAYS + M1_DAYS)
    last = d.index[-1].normalize()
    days = pd.date_range(first, last, freq="D")
    end = days[rnd.randrange(len(days))] + pd.Timedelta(days=1)          # 이 날 끝까지
    wts = sorted({pd.Timestamp((int(t) - KST_SEC) * 10**9, tz="UTC") for t in wrong})
    wts = [t for t in wts if first <= t.normalize() <= last]
    if wts:                              # 오답 노트: 그 시각들이 가장 많이 들어가는 5일을 고름
        best = None
        for t in wts:
            e = t.normalize() + pd.Timedelta(days=1)
            k = sum(1 for x in wts if e - pd.Timedelta(days=Q_DAYS) <= x < e - pd.Timedelta(minutes=15))
            if best is None or k > best[0] or (k == best[0] and rnd.random() < 0.5):
                best = (k, e)
        end = best[1]
    t0 = end - pd.Timedelta(days=M1_DAYS)
    m1 = d[(d.index >= t0) & (d.index < end)]
    h15 = resample(d[(d.index >= t0 - pd.Timedelta(days=H15_DAYS)) & (d.index < t0)], "15min")
    h5 = resample(d[(d.index >= t0 - pd.Timedelta(days=H5_DAYS)) & (d.index < t0)], "5min")
    a15 = resample(d[(d.index >= t0 - pd.Timedelta(days=H15_DAYS)) & (d.index < end)], "15min")
    cnt = d[(d.index >= t0) & (d.index < end)]["open"].resample("15min").count()
    a15["n"] = cnt.reindex(a15.index).fillna(0)
    a15["avg"] = (a15.high - a15.low).shift(1).rolling(20).mean()
    a15["shape"] = [classify(r.open, r.high, r.low, r.close, r.avg) for r in a15.itertuples()]
    cand = a15[(a15.index >= end - pd.Timedelta(days=Q_DAYS)) & (a15.index < end - pd.Timedelta(minutes=15))
               & (a15.n >= 14) & ((a15.high - a15.low) >= 0.6 * a15.avg)]
    if wts:
        hit = [t for t in wts if t in a15.index and end - pd.Timedelta(days=Q_DAYS) <= t < end - pd.Timedelta(minutes=15)]
        if hit:
            rnd.shuffle(hit)
            hit = hit[:len(SHAPES) * PER_SHAPE]
            qs = [{"t": int(p.value // 10**9) + KST_SEC, "ans": a15.loc[p, "shape"]} for p in hit]
            return {"m1": encode(m1), "h15": encode(h15), "h5": encode(h5), "q": qs, "sess": "all", "wrong": True,
                    "range": [str((t0 + pd.Timedelta(hours=9)).date()), str((end + pd.Timedelta(hours=9) - pd.Timedelta(days=1)).date())]}
    cand = cand[in_sess(cand.index, sess)]
    picks = []
    for sh in SHAPES:
        c = cand[cand["shape"] == sh]
        picks += list(c.sample(min(PER_SHAPE, len(c)), random_state=rnd.randrange(10**6)).index)
    rest = cand.drop(index=picks, errors="ignore")
    need = len(SHAPES) * PER_SHAPE - len(picks)
    if need > 0 and len(rest):
        picks += list(rest.sample(min(need, len(rest)), random_state=rnd.randrange(10**6)).index)
    rnd.shuffle(picks)
    qs = [{"t": int(p.value // 10**9) + KST_SEC, "ans": a15.loc[p, "shape"]} for p in picks]
    return {"m1": encode(m1), "h15": encode(h15), "h5": encode(h5), "q": qs, "sess": sess, "wrong": False,
            "range": [str((t0 + pd.Timedelta(hours=9)).date()), str((end + pd.Timedelta(hours=9) - pd.Timedelta(days=1)).date())]}


if not DATA_PATH.exists():
    st.error("데이터 파일이 없어요: data/xauusd_1m.parquet")
    st.stop()

if "seed" not in st.session_state:
    st.session_state.seed = random.randrange(10**9)
    st.session_state.last_new = None
    st.session_state.sess = "all"
    st.session_state.wrong = ()

st.markdown("<style>.block-container{padding:0.4rem 0.3rem 1rem;max-width:560px}header{visibility:hidden}</style>",
            unsafe_allow_html=True)
ss = st.session_state
batch = make_batch(ss.seed, ss.sess, ss.wrong)
need = 1 if batch.get("wrong") else 4 if ss.sess != "all" else 7
for k in range(8):                      # 문제가 너무 적은 기간(휴장 등)이면 다른 날짜로 (계속 적으면 조건을 풀어요)
    if len(batch["q"]) >= need:
        break
    if k == 3:
        ss.wrong = ()
    if k == 5:
        ss.sess, need = "all", 7
    ss.seed = random.randrange(10**9)
    batch = make_batch(ss.seed, ss.sess, ss.wrong)
val = game(data=batch, rkey=f"{ss.seed}-{ss.sess}-{len(ss.wrong)}", key="g15", default=None)
if isinstance(val, dict) and val.get("new") and val.get("new") != ss.last_new:
    ss.last_new = val.get("new")
    ss.seed = random.randrange(10**9)
    ss.sess = val.get("sess") if val.get("sess") in SESS_H else "all"
    ss.wrong = tuple(int(t) for t in (val.get("wrong") or [])[-300:] if isinstance(t, (int, float)))
    st.rerun()
st.caption(f"골드 15분봉 맞히기 {APP_VERSION} · XAUUSD 1분봉 (Dukascopy) · 이번 묶음 {batch['range'][0]} ~ {batch['range'][1]} · {len(batch['q'])}문제")
