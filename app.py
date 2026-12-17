"""
골드 15분봉 맞히기  (Gold 15m Candle Game)
버전: v1.1.0  (2026-12-17)

[현재 기능]
- 골드(XAUUSD) 실제 1분봉 데이터(Dukascopy, BID)로 문제를 만듭니다. 5·15·30분봉은 1분봉을 묶어서 계산합니다.
- 한 문제: 과거의 아무 15분 시점을 무작위로 고르고, 그 직전까지의 1분봉(60이평)·5분봉·30분봉을 보여 줍니다.
  30분봉은 그 시점까지 만들어진 만큼만(진행 중인 봉 포함) 보여 줍니다. 미래 데이터는 정답 공개 전엔 쓰지 않습니다.
- 다음 15분봉이 7가지 모양 중 무엇일지 하나를 고릅니다.
  장대 양봉 / 양봉 / 도지 / 윗꼬리 긴 봉 / 아랫꼬리 긴 봉 / 음봉 / 장대 음봉
- 모드: 연습(무제한) / 도전 10문제(끝나면 등급, "아무거나 찍기"·"한 가지만 고르기" 기준과 비교).
- 확신 걸기: 켜고 맞히면 점수 2배, 틀리면 -5점 (내 확신이 맞는지 훈련).
- 상황 칩(켜기/끄기): 가격과 1분 60이평의 위치·거리, 60이평 기울기(10분), 직전 15분봉 평균 길이, 진행 중인 30분봉.
- 정답 공개: 실제 15분봉 그림과 시가·고가·저가·종가, 차트의 노란 칸에 그 15분 동안의 실제 흐름.
- 복기: 전체 데이터에서 "같은 시간대(±1시간) + 같은 60이평 위치"였던 때 다음 15분봉 모양 비율 막대그래프.
- 점수: 모양 정답 +10점(연속 정답 보너스 +2점씩, 최대 +10), 모양은 틀렸지만 방향(양/음)만 맞으면 +3점.
- 기록: 점수, 푼 문제, 정답률, 연속 정답, 최고 연속, 모양별 정답률, 자주 헷갈린 짝, 최근 기록 표, CSV 내려받기.
- 설정: 시간대 고르기(전체/아시아/런던/뉴욕, 한국 시간), 60이평 보기, 상황 칩 보기, 날짜 숨기기.
- 휴대폰 세로 화면에 맞춘 배치, 어두운 화면 + 금색 강조, 한국식 색(양봉 빨강, 음봉 파랑).

[모양 판정 기준]  몸통=|종가-시가|, 길이=고가-저가, 평균 길이=직전 15분봉 20개의 평균 길이
 1) 도지: 몸통이 길이의 15% 이하
 2) 윗꼬리 긴 봉: 윗꼬리가 길이의 50% 이상이고 아랫꼬리의 2배 이상
 3) 아랫꼬리 긴 봉: 아랫꼬리가 길이의 50% 이상이고 윗꼬리의 2배 이상
 4) 장대 양봉/음봉: 몸통이 길이의 65% 이상이고 길이가 평균 길이의 1.2배 이상
 5) 나머지는 방향에 따라 양봉/음봉
 (위에서부터 먼저 맞는 것 하나로 정합니다)

[변경 이력]
- v1.1.0 (2026-12-17): 도전 10문제 모드와 등급, 확신 걸기, 상황 칩, 복기 막대그래프(같은 상황의 모양 비율),
                       자주 헷갈린 짝, 금색 디자인. 모든 15분봉 모양을 미리 계산해 문제를 빠르게 냄.
- v1.0.0 (2026-12-17): 첫 버전. 실제 골드 데이터, 7가지 모양 맞히기, 점수·연속 정답·기록, 시간대 고르기.
"""
from __future__ import annotations

import datetime as dt
import random
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

APP_VERSION = "v1.1.0"
DATA_PATH = Path(__file__).parent / "data" / "xauusd_1m.parquet"
KST = "Asia/Seoul"
UP, DOWN, GOLD, GRAY = "#f04452", "#3d7bf5", "#f5b301", "#9ca3af"
CHALLENGE_N = 10

SHAPES = ["장대 양봉", "양봉", "도지", "윗꼬리 긴 봉", "아랫꼬리 긴 봉", "음봉", "장대 음봉"]
SHAPE_OHLC = {  # 보기 그림용 표준 모양 (시가, 고가, 저가, 종가), 0~100
    "장대 양봉": (10, 100, 4, 96),
    "양봉": (38, 86, 22, 66),
    "도지": (50, 84, 16, 52),
    "윗꼬리 긴 봉": (20, 100, 12, 33),
    "아랫꼬리 긴 봉": (80, 88, 0, 67),
    "음봉": (66, 80, 16, 38),
    "장대 음봉": (96, 100, 4, 10),
}
SESSIONS = {"전체": None, "아시아 09~16시": (9, 16), "런던 16~21시": (16, 21), "뉴욕 21~02시": (21, 2)}
WEEKDAY_KO = "월화수목금토일"

st.set_page_config(page_title="골드 15분봉 맞히기", page_icon="🥇", layout="centered")
st.markdown(
    f"""
    <style>
    .block-container {{padding-top: 1rem; padding-bottom: 3rem; padding-left: .7rem; padding-right: .7rem; max-width: 720px;}}
    .hero {{background: linear-gradient(135deg, rgba(245,179,1,.22), rgba(245,179,1,.03));
            border:1px solid rgba(245,179,1,.35); border-radius:14px; padding:.55rem .8rem; margin-bottom:.5rem;}}
    .hero h3 {{margin:0; padding:0; font-size:1.15rem;}}
    .hero small {{opacity:.7}}
    .score-row {{display:flex; gap:.35rem; margin:.2rem 0 .5rem 0;}}
    .score-box {{flex:1; background:rgba(255,255,255,.05); border:1px solid rgba(255,255,255,.07);
                 border-radius:10px; padding:.3rem .1rem; text-align:center;}}
    .score-box b {{display:block; font-size:1.15rem; color:{GOLD};}}
    .score-box span {{font-size:.68rem; opacity:.75;}}
    .q {{font-size:.98rem; margin:.25rem 0 .3rem 0;}}
    .chips {{display:flex; flex-wrap:wrap; gap:.3rem; margin:.1rem 0 .4rem 0;}}
    .chip {{font-size:.72rem; padding:.18rem .5rem; border-radius:999px; background:rgba(255,255,255,.07);
            border:1px solid rgba(255,255,255,.1);}}
    .chip.up {{color:{UP}; border-color:rgba(240,68,82,.45);}}
    .chip.down {{color:{DOWN}; border-color:rgba(61,123,245,.45);}}
    .result {{border-radius:12px; padding:.65rem .85rem; margin:.4rem 0; font-size:1.02rem;}}
    .ok {{background:rgba(34,197,94,.16); border:1px solid rgba(34,197,94,.6);}}
    .half {{background:rgba(245,179,1,.14); border:1px solid rgba(245,179,1,.6);}}
    .ng {{background:rgba(240,68,82,.13); border:1px solid rgba(240,68,82,.55);}}
    .legend {{display:flex; justify-content:space-between; gap:.1rem; margin:.3rem 0 .2rem 0;
              background:rgba(255,255,255,.03); border-radius:10px; padding:.3rem .2rem;}}
    .legend div {{width:14%; text-align:center; font-size:.6rem; line-height:1.15; opacity:.9}}
    .grade {{text-align:center; padding:.8rem; border-radius:14px; border:1px solid rgba(245,179,1,.5);
             background:rgba(245,179,1,.08); margin:.4rem 0;}}
    .grade b {{font-size:2.6rem; color:{GOLD}; display:block; line-height:1.1}}
    </style>
    """,
    unsafe_allow_html=True,
)


# ================================================================ 데이터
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


def direction(shape: str) -> str:
    return {"장대 양봉": "up", "양봉": "up", "장대 음봉": "down", "음봉": "down"}.get(shape, "none")


def resample(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    out = df.resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    return out.dropna(subset=["open"])


@st.cache_data(show_spinner="골드 데이터 불러오는 중…")
def load_data() -> pd.DataFrame:
    df = pd.read_parquet(DATA_PATH)
    df["time"] = pd.to_datetime(df["time"], utc=True)
    df = df.set_index("time").sort_index()
    df["ma60"] = df["close"].rolling(60).mean()
    return df


@st.cache_data(show_spinner="문제 은행 만드는 중…")
def build_bank(_df: pd.DataFrame, n: int) -> pd.DataFrame:
    """문제로 쓸 수 있는 모든 15분봉과 그 모양, 직전 상황을 미리 계산합니다.
    상황(60이평 위치·기울기, 평균 길이)은 모두 그 15분봉이 시작되기 전 데이터로만 계산합니다."""
    r = _df.resample("15min", label="left", closed="left")
    b = pd.DataFrame({
        "open": r["open"].first(), "high": r["high"].max(), "low": r["low"].min(),
        "close": r["close"].last(), "cnt": r["close"].count(),
        "prev_close": r["close"].last().shift(1), "prev_ma": r["ma60"].last().shift(1),
    })
    b["hist"] = b["cnt"].shift(1).rolling(10).sum()  # 직전 150분 동안의 1분봉 개수
    full = b[b["cnt"] > 0]
    rng = full["high"] - full["low"]
    b["avg_rng"] = rng.shift(1).rolling(20, min_periods=8).mean().reindex(b.index)
    b["ma_slope"] = _df["ma60"].diff(10).resample("15min", label="left", closed="left").last().shift(1)
    b = b[(b["cnt"] >= 13) & (b["hist"] >= 135) & b["avg_rng"].notna() & b["prev_ma"].notna()].copy()
    b["shape"] = [classify(o, h, l, c, a) for o, h, l, c, a in
                  zip(b["open"], b["high"], b["low"], b["close"], b["avg_rng"])]
    b["hour"] = b.index.tz_convert(KST).hour
    b["ma_side"] = np.where(b["prev_close"] >= b["prev_ma"], "위", "아래")
    return b


def in_session(hours, session: str):
    rng = SESSIONS[session]
    if not rng:
        return np.ones(len(hours), dtype=bool)
    a, z = rng
    return (hours >= a) & (hours < z) if a < z else (hours >= a) | (hours < z)


def new_round(bank: pd.DataFrame, session: str) -> dict:
    pool = bank[in_session(bank["hour"].to_numpy(), session)]
    t = random.choice(list(pool.index))
    row = bank.loc[t]
    return {"t": t, "ohlc": (float(row.open), float(row.high), float(row.low), float(row.close)),
            "avg_rng": float(row.avg_rng), "answer": row["shape"], "guess": None, "pts": 0, "bet": False}


# ================================================================ 그림
def candle_svg(o, h, l, c, w=44, hgt=70, lo=None, hi=None, color=None) -> str:
    lo = l if lo is None else lo
    hi = h if hi is None else hi
    span = max(hi - lo, 1e-9)
    y = lambda v: 4 + (hi - v) / span * (hgt - 8)  # noqa: E731
    col = color or (UP if c >= o else DOWN)
    top, bot = y(max(o, c)), y(min(o, c))
    cx = w / 2
    return (f'<svg width="{w}" height="{hgt}" viewBox="0 0 {w} {hgt}" xmlns="http://www.w3.org/2000/svg">'
            f'<line x1="{cx}" y1="{y(h):.1f}" x2="{cx}" y2="{y(l):.1f}" stroke="{col}" stroke-width="2"/>'
            f'<rect x="{w * .27:.1f}" y="{top:.1f}" width="{w * .46:.1f}" height="{max(bot - top, 2):.1f}" '
            f'fill="{col}" rx="1.5"/></svg>')


def shape_legend_html() -> str:
    cells = []
    for name in SHAPES:
        o, h, l, c = SHAPE_OHLC[name]
        cells.append(f"<div>{candle_svg(o, h, l, c, 30, 50, 0, 100, GRAY if name == '도지' else None)}"
                     f"<br>{name}</div>")
    return '<div class="legend">' + "".join(cells) + "</div>"


def chart(df: pd.DataFrame, title: str, height: int, ma: pd.Series | None = None,
          split_at: pd.Timestamp | None = None) -> go.Figure:
    x = df.index.tz_convert(KST).strftime("%H:%M")
    fig = go.Figure(go.Candlestick(
        x=x, open=df.open, high=df.high, low=df.low, close=df.close,
        increasing_line_color=UP, increasing_fillcolor=UP, decreasing_line_color=DOWN,
        decreasing_fillcolor=DOWN, line_width=1, hoverinfo="skip"))
    if ma is not None:
        fig.add_trace(go.Scatter(x=x, y=ma.reindex(df.index), mode="lines",
                                 line=dict(color=GOLD, width=1.5), hoverinfo="skip"))
    if split_at is not None:
        pos = int((df.index < split_at).sum())
        if pos < len(df):
            fig.add_vrect(x0=pos - .5, x1=len(df) - .5, fillcolor="rgba(245,179,1,.12)", line_width=0, layer="below")
            fig.add_vline(x=pos - .5, line=dict(color=GOLD, width=1, dash="dot"))
    last = df.close.iloc[-1]
    fig.update_layout(
        title=dict(text=f"{title}  <span style='font-size:11px;color:{GRAY}'>{last:,.2f}</span>",
                   font=dict(size=13), x=.01, y=.97),
        height=height, margin=dict(l=2, r=2, t=26, b=2), showlegend=False, dragmode=False,
        xaxis_rangeslider_visible=False, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(255,255,255,.02)")
    fig.update_xaxes(type="category", nticks=6, showgrid=False, tickfont=dict(size=9, color=GRAY))
    fig.update_yaxes(side="right", tickfont=dict(size=9, color=GRAY), gridcolor="rgba(255,255,255,.06)",
                     tickformat=",.0f")
    return fig


def show(fig: go.Figure):
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "staticPlot": True})


def dist_chart(dist: pd.Series, answer: str, guess: str, title: str) -> go.Figure:
    dist = dist.reindex(SHAPES).fillna(0) * 100
    colors = [GOLD if s == answer else ("rgba(255,255,255,.55)" if s == guess else "rgba(255,255,255,.18)")
              for s in SHAPES]
    fig = go.Figure(go.Bar(x=dist.values, y=SHAPES, orientation="h", marker_color=colors,
                           text=[f"{v:.0f}%" for v in dist.values], textposition="outside",
                           textfont=dict(size=10), hoverinfo="skip"))
    fig.update_layout(title=dict(text=title, font=dict(size=12), x=.01), height=245,
                      margin=dict(l=2, r=30, t=28, b=2), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", showlegend=False)
    fig.update_xaxes(visible=False, range=[0, max(dist.max() * 1.25, 10)])
    fig.update_yaxes(autorange="reversed", tickfont=dict(size=10))
    return fig


# ================================================================ 상태
KEYS = {"score": 0, "rounds": 0, "correct": 0, "streak": 0, "best": 0, "history": None, "round": None,
        "ch_start": None}


def init_state():
    for k, v in KEYS.items():
        st.session_state.setdefault(k, [] if k == "history" else v)


def reset_state():
    for k in KEYS:
        st.session_state.pop(k, None)


def submit(guess: str, bet: bool, mode: str):
    ss = st.session_state
    r = ss["round"]
    r["guess"], r["bet"] = guess, bet
    ss["rounds"] += 1
    if guess == r["answer"]:
        ss["streak"] += 1
        ss["correct"] += 1
        pts = (10 + min(2 * (ss["streak"] - 1), 10)) * (2 if bet else 1)
    else:
        ss["streak"] = 0
        pts = 3 if direction(guess) != "none" and direction(guess) == direction(r["answer"]) else 0
        if bet:
            pts = -5
    ss["best"] = max(ss["best"], ss["streak"])
    ss["score"] += pts
    r["pts"] = pts
    o, h, l, c = r["ohlc"]
    ss["history"].append({"시점(KST)": r["t"].tz_convert(KST).strftime("%Y-%m-%d %H:%M"), "모드": mode,
                          "내 답": guess, "정답": r["answer"], "확신": "예" if bet else "", "점수": pts,
                          "시가": o, "고가": h, "저가": l, "종가": c})


def grade(n_ok: int) -> str:
    return "S" if n_ok >= 6 else "A" if n_ok >= 5 else "B" if n_ok >= 4 else "C" if n_ok >= 3 else "D"


RULES_MD = (
    "- **도지**: 몸통이 전체 길이의 15% 이하\n"
    "- **윗꼬리 긴 봉**: 윗꼬리가 전체의 절반 이상이고 아랫꼬리의 2배 이상\n"
    "- **아랫꼬리 긴 봉**: 아랫꼬리가 전체의 절반 이상이고 윗꼬리의 2배 이상\n"
    "- **장대 양봉/음봉**: 몸통이 65% 이상이고, 길이가 직전 15분봉 20개 평균의 1.2배 이상\n"
    "- 나머지는 **양봉/음봉**\n\n"
    "**점수**: 모양 정답 +10점(연속 정답이면 +2점씩 더, 최대 +10), 방향만 맞으면 +3점. "
    "💎 확신을 걸면 정답일 때 2배, 틀리면 -5점.\n\n"
    "**도전 등급**: 10문제 중 S 6개 이상 · A 5개 · B 4개 · C 3개 · D 그 아래"
)


# ================================================================ 화면
def main():
    init_state()
    ss = st.session_state
    if not DATA_PATH.exists():
        st.error("데이터 파일이 아직 없어요. GitHub의 '골드 데이터 받기' 작업을 먼저 실행해 주세요.")
        return
    df = load_data()
    bank = build_bank(df, len(df))

    with st.sidebar:
        st.markdown("### ⚙️ 설정")
        session = st.selectbox("시간대 (한국 시간)", list(SESSIONS))
        show_ma = st.toggle("1분봉 60이평 보기", value=True)
        show_chips = st.toggle("상황 칩 보기", value=True)
        hide_date = st.toggle("날짜 숨기기", value=True)
        st.divider()
        if st.button("기록 모두 지우기", width="stretch"):
            reset_state()
            st.rerun()
        st.caption(f"데이터: XAUUSD 1분봉 · Dukascopy(BID)\n\n"
                   f"{df.index.min().tz_convert(KST):%Y-%m-%d} ~ {df.index.max().tz_convert(KST):%Y-%m-%d}\n\n"
                   f"1분봉 {len(df):,}개 · 문제 {len(bank):,}개\n\n버전 {APP_VERSION}")

    st.markdown(f'<div class="hero"><h3>🥇 골드 15분봉 맞히기</h3>'
                f'<small>실제 XAUUSD 차트 · 1분·5분·30분봉을 보고 다음 15분봉 모양 고르기 · {APP_VERSION}</small></div>',
                unsafe_allow_html=True)
    mode = st.segmented_control("모드", ["연습", f"도전 {CHALLENGE_N}문제"], default="연습",
                                label_visibility="collapsed", key="mode") or "연습"
    challenge = mode != "연습"
    if challenge and ss["ch_start"] is None:
        ss["ch_start"] = len(ss["history"])
        ss["round"] = None
    if not challenge and ss["ch_start"] is not None:
        ss["ch_start"] = None

    ch_hist = ss["history"][ss["ch_start"]:] if challenge else []
    acc = f"{ss['correct'] / ss['rounds'] * 100:.0f}%" if ss["rounds"] else "-"
    second = (f"<b>{len(ch_hist)}/{CHALLENGE_N}</b><span>도전 진행</span>" if challenge
              else f"<b>{ss['rounds']}</b><span>푼 문제</span>")
    st.markdown(f"""<div class="score-row">
        <div class="score-box"><b>{ss['score']}</b><span>점수</span></div>
        <div class="score-box">{second}</div>
        <div class="score-box"><b>{acc}</b><span>정답률</span></div>
        <div class="score-box"><b>🔥{ss['streak']}</b><span>연속 · 최고 {ss['best']}</span></div>
        </div>""", unsafe_allow_html=True)

    if challenge and len(ch_hist) >= CHALLENGE_N and ss["round"] is None:
        show_challenge_result(ch_hist[:CHALLENGE_N], bank, session)
        return

    if ss["round"] is None:
        ss["round"] = new_round(bank, session)
    r = ss["round"]
    t = r["t"]
    t_kst = t.tz_convert(KST)
    revealed = r["guess"] is not None
    wd = WEEKDAY_KO[t_kst.weekday()]
    when = f"{wd}요일 {t_kst:%H:%M}" if hide_date else f"{t_kst:%Y-%m-%d}({wd}) {t_kst:%H:%M}"
    st.markdown(f'<div class="q">⏱ <b>{when}</b> 에 시작하는 <b style="color:{GOLD}">다음 15분봉</b>은?</div>',
                unsafe_allow_html=True)

    end = t + pd.Timedelta(minutes=15)
    one = pd.Timedelta(seconds=1)
    past = df.loc[: t - one]
    view = df.loc[: (end if revealed else t) - one]

    if show_chips:
        row = bank.loc[t]
        gap = row.prev_close - row.prev_ma
        slope = row.ma_slope
        m30 = resample(past.loc[t - pd.Timedelta(minutes=30):], "30min").iloc[-1]
        prog = int((t - m30.name).total_seconds() // 60)
        m30_dir = "양봉" if m30.close >= m30.open else "음봉"
        m30_txt = f"직전 30분봉 {m30_dir}로 마감" if prog >= 30 else f"30분봉 {prog}분째 {m30_dir} 진행 중"
        st.markdown(
            f'<div class="chips">'
            f'<span class="chip {"up" if gap >= 0 else "down"}">60이평 {"위" if gap >= 0 else "아래"} {abs(gap):.2f}</span>'
            f'<span class="chip {"up" if slope >= 0 else "down"}">기울기 {"↗" if slope >= 0 else "↘"} {slope:+.2f}</span>'
            f'<span class="chip">15분봉 평균 길이 {row.avg_rng:.2f}</span>'
            f'<span class="chip">{m30_txt}</span></div>', unsafe_allow_html=True)

    m1 = view.loc[t - pd.Timedelta(minutes=90):]
    show(chart(m1, "1분봉" + (" · 60이평" if show_ma else ""), 250, view["ma60"] if show_ma else None,
               t if revealed else None))
    show(chart(resample(view.loc[t - pd.Timedelta(hours=3):], "5min"), "5분봉", 200, None, t if revealed else None))
    show(chart(resample(past.loc[t - pd.Timedelta(hours=12):], "30min"), "30분봉 (진행 중인 봉 포함)", 200))

    if not revealed:
        st.markdown(shape_legend_html(), unsafe_allow_html=True)
        guess = st.pills("모양 고르기", SHAPES, key=f"pick_{ss['rounds']}", label_visibility="collapsed")
        bet = st.toggle("💎 확신 걸기 (맞히면 2배, 틀리면 -5점)", key=f"bet_{ss['rounds']}")
        if st.button("정답 확인" if guess else "모양을 하나 고르세요", type="primary", width="stretch",
                     disabled=guess is None):
            submit(guess, bet, mode)
            st.rerun()
    else:
        show_reveal(r, bank, challenge and len(ch_hist) >= CHALLENGE_N)

    show_records()


def show_reveal(r: dict, bank: pd.DataFrame, last_of_challenge: bool):
    ss = st.session_state
    o, h, l, c = r["ohlc"]
    ans, g, pts = r["answer"], r["guess"], r["pts"]
    bet = " 💎" if r["bet"] else ""
    if g == ans:
        cls, msg = "ok", f"✅ 정답! <b>{ans}</b> · <b>+{pts}점</b>{bet}"
    elif pts > 0:
        cls, msg = "half", f"🟡 방향은 맞았어요. 정답은 <b>{ans}</b> · +{pts}점"
    else:
        cls, msg = "ng", f"❌ 정답은 <b>{ans}</b> · 내 답 {g} · {pts:+d}점{bet}"
    st.markdown(f'<div class="result {cls}">{msg}</div>', unsafe_allow_html=True)
    rng = h - l
    body = abs(c - o)
    st.markdown(
        f"""<div style="display:flex;gap:.9rem;align-items:center;margin:.2rem 0 .4rem 0">
        {candle_svg(o, h, l, c, 54, 112)}
        <div style="font-size:.84rem;line-height:1.6">
        시가 {o:,.2f} → 종가 <b>{c:,.2f}</b> ({c - o:+.2f})<br>고가 {h:,.2f} · 저가 {l:,.2f}<br>
        길이 {rng:.2f} (평균의 {rng / max(r['avg_rng'], 1e-9):.1f}배) · 몸통 {body / max(rng, 1e-9) * 100:.0f}%<br>
        윗꼬리 {h - max(o, c):.2f} · 아랫꼬리 {min(o, c) - l:.2f}</div></div>""", unsafe_allow_html=True)
    st.caption("차트의 노란 칸이 정답 15분 동안의 실제 움직임이에요.")

    row = bank.loc[r["t"]]
    hr = int(row.hour)
    hd = (bank["hour"] - hr) % 24
    near = bank[((hd <= 1) | (hd >= 23)) & (bank["ma_side"] == row.ma_side)]
    near = near[near.index != r["t"]]
    dist = near["shape"].value_counts(normalize=True)
    if len(dist):
        show(dist_chart(dist, ans, g, f"복기 · 같은 시간대(±1시간), 60이평 {row.ma_side}였던 {len(near):,}번"))
        st.caption(f"이런 상황에서 가장 많이 나온 모양은 **{dist.idxmax()}**({dist.max() * 100:.0f}%)이에요. "
                   "금색이 이번 정답, 흰색이 내 답이에요. 감이 이 비율보다 나은지 계속 비교해 보세요.")

    label = "결과 보기 🏁" if last_of_challenge else "다음 문제 ▶"
    if st.button(label, type="primary", width="stretch"):
        ss["round"] = None
        st.rerun()


def show_challenge_result(hist: list, bank: pd.DataFrame, session: str):
    ss = st.session_state
    h = pd.DataFrame(hist)
    n_ok = int((h["내 답"] == h["정답"]).sum())
    pool = bank[in_session(bank["hour"].to_numpy(), session)]
    base = pool["shape"].value_counts(normalize=True)
    one_shape = base.max() * CHALLENGE_N
    rand = CHALLENGE_N / len(SHAPES)
    st.markdown(f'<div class="grade"><span>도전 결과</span><b>{grade(n_ok)}</b>'
                f'{n_ok}/{CHALLENGE_N} 정답 · {int(h["점수"].sum())}점</div>', unsafe_allow_html=True)
    if n_ok > one_shape + 1:
        verdict = "기준보다 잘 읽었어요 👏"
    elif n_ok >= one_shape - 1:
        verdict = "아직 기준과 비슷해요. 복기 그래프와 헷갈린 짝을 같이 보세요."
    else:
        verdict = "기준보다 낮아요. 복기 그래프에서 이 시간대에 흔한 모양부터 익혀 보세요."
    st.markdown(f"- 아무거나 찍으면 평균 **{rand:.1f}개**\n"
                f"- 가장 흔한 모양(**{base.idxmax()}**)만 계속 고르면 평균 **{one_shape:.1f}개**\n"
                f"- 내 결과 **{n_ok}개** → {verdict}")
    st.dataframe(h[["시점(KST)", "내 답", "정답", "확신", "점수"]], width="stretch", hide_index=True)
    if st.button("새 도전 시작 🔁", type="primary", width="stretch"):
        ss["ch_start"] = len(ss["history"])
        ss["round"] = None
        st.rerun()
    show_records()


def show_records():
    ss = st.session_state
    if ss["history"]:
        with st.expander("📊 내 기록"):
            hist = pd.DataFrame(ss["history"])
            by = pd.DataFrame({"나온 횟수": hist.groupby("정답").size(),
                               "맞힘": (hist["내 답"] == hist["정답"]).groupby(hist["정답"]).sum()})
            by["정답률"] = (by["맞힘"] / by["나온 횟수"] * 100).round(0).astype(int).astype(str) + "%"
            st.markdown("**모양별 정답률**")
            st.dataframe(by.reindex([s for s in SHAPES if s in by.index]), width="stretch")
            wrong = hist[hist["내 답"] != hist["정답"]]
            if len(wrong):
                pairs = (wrong["정답"] + " → " + wrong["내 답"]).value_counts().head(3)
                st.markdown("**자주 헷갈린 짝 (정답 → 내 답)**  \n" +
                            "  \n".join(f"- {p} · {n}번" for p, n in pairs.items()))
            st.markdown("**최근 기록**")
            st.dataframe(hist[["시점(KST)", "내 답", "정답", "확신", "점수"]].iloc[::-1].head(30),
                         width="stretch", hide_index=True)
            st.download_button("기록 CSV 내려받기", hist.to_csv(index=False).encode("utf-8-sig"),
                               file_name=f"gold15_game_{dt.date.today()}.csv", mime="text/csv", width="stretch")
    with st.expander("ℹ️ 모양은 어떻게 정하나요?"):
        st.markdown(RULES_MD)


main()
