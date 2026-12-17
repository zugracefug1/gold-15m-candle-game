"""
골드 15분봉 맞히기  (Gold 15m Candle Game)
버전: v1.0.0  (2026-12-17)

[현재 기능]
- 골드(XAUUSD) 실제 1분봉 데이터(Dukascopy, BID)로 게임을 만듭니다. 5·15·30분봉은 1분봉을 묶어서 계산합니다.
- 한 판: 과거의 아무 15분 시점을 무작위로 고르고, 그 직전까지의 1분봉(60이평 포함)·5분봉·30분봉을 보여 줍니다.
  30분봉은 그 시점까지 만들어진 만큼만(진행 중인 봉 포함) 보여 줍니다.
- 다음 15분봉이 아래 7가지 모양 중 무엇일지 하나를 고릅니다.
  장대 양봉 / 양봉 / 도지 / 윗꼬리 긴 봉 / 아랫꼬리 긴 봉 / 음봉 / 장대 음봉
- 정답 공개: 실제 15분봉 모양, 시가·고가·저가·종가, 그 15분 동안의 1분봉 흐름을 보여 줍니다.
- 점수: 모양 정답 +10점(연속 정답 보너스 +2점씩 추가, 최대 +10), 모양은 틀렸지만 방향(양/음)만 맞으면 +3점.
- 기록: 판 수, 정답률, 연속 정답, 최고 연속, 모양별 정답률, 최근 기록 표, CSV 내려받기.
- 설정: 세션 고르기(전체/아시아/런던/뉴욕, 한국 시간 기준), 1분봉 60이평 켜기/끄기, 날짜 숨기기.
- 휴대폰 화면에 맞춘 세로 배치, 한국식 색(양봉 빨강, 음봉 파랑).

[모양 판정 기준]  몸통=|종가-시가|, 범위=고가-저가, 평균범위=직전 15분봉 20개의 평균 범위
 1) 도지: 몸통이 범위의 15% 이하
 2) 윗꼬리 긴 봉: 윗꼬리가 범위의 50% 이상이고 아랫꼬리의 2배 이상
 3) 아랫꼬리 긴 봉: 아랫꼬리가 범위의 50% 이상이고 윗꼬리의 2배 이상
 4) 장대 양봉/음봉: 몸통이 범위의 65% 이상이고 범위가 평균범위의 1.2배 이상
 5) 나머지는 방향에 따라 양봉/음봉
 (위에서부터 먼저 맞는 것 하나로 정합니다)

[변경 이력]
- v1.0.0 (2026-12-17): 첫 버전. 실제 골드 데이터, 7가지 모양 맞히기, 점수·연속 정답·기록, 세션 필터.
"""
from __future__ import annotations

import datetime as dt
import random
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

APP_VERSION = "v1.0.0"
DATA_PATH = Path(__file__).parent / "data" / "xauusd_1m.parquet"
KST = "Asia/Seoul"
UP, DOWN = "#ef4444", "#3b82f6"  # 양봉 빨강, 음봉 파랑

SHAPES = ["장대 양봉", "양봉", "도지", "윗꼬리 긴 봉", "아랫꼬리 긴 봉", "음봉", "장대 음봉"]
# 보기 그림용 표준 모양 (시가, 고가, 저가, 종가) - 0~100 범위
SHAPE_OHLC = {
    "장대 양봉": (12, 100, 5, 95),
    "양봉": (35, 85, 20, 68),
    "도지": (50, 82, 18, 52),
    "윗꼬리 긴 봉": (22, 100, 15, 34),
    "아랫꼬리 긴 봉": (78, 85, 0, 66),
    "음봉": (68, 82, 15, 35),
    "장대 음봉": (95, 100, 5, 12),
}
SESSIONS = {  # 한국 시간 기준 시각 범위
    "전체": None,
    "아시아 (09~16시)": (9, 16),
    "런던 (16~21시)": (16, 21),
    "뉴욕 (21~02시)": (21, 2),
}
WEEKDAY_KO = "월화수목금토일"

st.set_page_config(page_title="골드 15분봉 맞히기", page_icon="🥇", layout="centered")
st.markdown(
    """
    <style>
    .block-container {padding-top: 1.2rem; padding-bottom: 3rem; padding-left: .8rem; padding-right: .8rem;}
    .score-row {display:flex; gap:.4rem; margin:.2rem 0 .6rem 0;}
    .score-box {flex:1; background:rgba(255,255,255,.06); border-radius:10px; padding:.35rem .2rem; text-align:center;}
    .score-box b {display:block; font-size:1.25rem;}
    .score-box span {font-size:.72rem; opacity:.75;}
    .result {border-radius:12px; padding:.7rem .9rem; margin:.4rem 0; font-size:1.05rem;}
    .ok {background:rgba(34,197,94,.18); border:1px solid rgba(34,197,94,.6);}
    .half {background:rgba(245,179,1,.15); border:1px solid rgba(245,179,1,.6);}
    .ng {background:rgba(239,68,68,.15); border:1px solid rgba(239,68,68,.55);}
    .legend {display:flex; flex-wrap:wrap; justify-content:space-between; gap:.15rem; margin:.2rem 0 .3rem 0;}
    .legend div {width:13.5%; text-align:center; font-size:.62rem; line-height:1.1;}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------- 데이터
@st.cache_data(show_spinner="골드 데이터 불러오는 중…")
def load_data() -> pd.DataFrame:
    df = pd.read_parquet(DATA_PATH)
    df["time"] = pd.to_datetime(df["time"], utc=True)
    return df.set_index("time").sort_index()


@st.cache_data(show_spinner=False)
def valid_targets(_df: pd.DataFrame, n: int) -> pd.DatetimeIndex:
    """문제로 쓸 수 있는 15분 시점: 정답 15분이 거의 다 있고, 직전 150분 데이터가 충분한 곳."""
    cnt = _df["close"].resample("15min").count()
    hist = cnt.shift(1).rolling(10).sum()  # 직전 150분
    ok = (cnt >= 13) & (hist >= 135)
    return cnt.index[ok.fillna(False)]


def resample(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    out = df.resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    )
    return out.dropna(subset=["open"])


def classify(o: float, h: float, l: float, c: float, avg_rng: float) -> str:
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
    if shape in ("장대 양봉", "양봉"):
        return "up"
    if shape in ("장대 음봉", "음봉"):
        return "down"
    return "none"


def new_round(df: pd.DataFrame, session: str) -> dict:
    targets = valid_targets(df, len(df))
    rng = SESSIONS[session]
    if rng:
        hrs = targets.tz_convert(KST).hour
        a, b = rng
        mask = (hrs >= a) & (hrs < b) if a < b else (hrs >= a) | (hrs < b)
        targets = targets[mask]
    t = random.choice(list(targets))
    end = t + pd.Timedelta(minutes=15)
    future = df.loc[t: end - pd.Timedelta(seconds=1)]
    o, h, l, c = future.open.iloc[0], future.high.max(), future.low.min(), future.close.iloc[-1]
    prev15 = resample(df.loc[t - pd.Timedelta(hours=8): t - pd.Timedelta(seconds=1)], "15min").tail(20)
    avg_rng = float((prev15.high - prev15.low).mean()) if len(prev15) else h - l
    return {
        "t": t,
        "ohlc": (float(o), float(h), float(l), float(c)),
        "avg_rng": avg_rng,
        "answer": classify(o, h, l, c, avg_rng),
        "guess": None,
        "pts": 0,
    }


# ---------------------------------------------------------------- 그림
def candle_svg(o, h, l, c, w=44, hgt=70, lo=None, hi=None, color=None) -> str:
    lo = l if lo is None else lo
    hi = h if hi is None else hi
    span = max(hi - lo, 1e-9)
    y = lambda v: 4 + (hi - v) / span * (hgt - 8)  # noqa: E731
    col = color or (UP if c >= o else DOWN)
    top, bot = y(max(o, c)), y(min(o, c))
    body_h = max(bot - top, 2)
    cx = w / 2
    return (
        f'<svg width="{w}" height="{hgt}" viewBox="0 0 {w} {hgt}" xmlns="http://www.w3.org/2000/svg">'
        f'<line x1="{cx}" y1="{y(h):.1f}" x2="{cx}" y2="{y(l):.1f}" stroke="{col}" stroke-width="2"/>'
        f'<rect x="{w * 0.28:.1f}" y="{top:.1f}" width="{w * 0.44:.1f}" height="{body_h:.1f}" fill="{col}" rx="1"/>'
        "</svg>"
    )


def shape_legend_html() -> str:
    cells = []
    for name in SHAPES:
        o, h, l, c = SHAPE_OHLC[name]
        col = "#a3a3a3" if name == "도지" else None
        cells.append(f"<div>{candle_svg(o, h, l, c, 34, 54, 0, 100, col)}<br>{name}</div>")
    return '<div class="legend">' + "".join(cells) + "</div>"


def chart(df: pd.DataFrame, title: str, height: int, ma: pd.Series | None = None,
          split_at: pd.Timestamp | None = None) -> go.Figure:
    x = df.index.tz_convert(KST).strftime("%H:%M")
    fig = go.Figure(
        go.Candlestick(
            x=x, open=df.open, high=df.high, low=df.low, close=df.close,
            increasing_line_color=UP, increasing_fillcolor=UP,
            decreasing_line_color=DOWN, decreasing_fillcolor=DOWN,
            line_width=1, hoverinfo="skip",
        )
    )
    if ma is not None:
        fig.add_trace(go.Scatter(x=x, y=ma.reindex(df.index), mode="lines",
                                 line=dict(color="#f5b301", width=1.4), hoverinfo="skip"))
    if split_at is not None:
        pos = int((df.index < split_at).sum())
        if pos < len(df):
            fig.add_vrect(x0=pos - 0.5, x1=len(df) - 0.5, fillcolor="rgba(245,179,1,.10)",
                          line_width=0, layer="below")
            fig.add_vline(x=pos - 0.5, line=dict(color="#f5b301", width=1, dash="dot"))
    fig.update_layout(
        title=dict(text=title, font=dict(size=13), x=0.01, y=0.97),
        height=height, margin=dict(l=4, r=4, t=26, b=4), showlegend=False,
        dragmode=False, xaxis_rangeslider_visible=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(type="category", nticks=6, showgrid=False, tickfont=dict(size=10))
    fig.update_yaxes(side="right", tickfont=dict(size=10), gridcolor="rgba(255,255,255,.07)")
    return fig


def show(fig: go.Figure):
    st.plotly_chart(fig, width="stretch",
                    config={"displayModeBar": False, "scrollZoom": False, "staticPlot": True})


# ---------------------------------------------------------------- 상태
def init_state():
    ss = st.session_state
    ss.setdefault("score", 0)
    ss.setdefault("rounds", 0)
    ss.setdefault("correct", 0)
    ss.setdefault("dir_ok", 0)
    ss.setdefault("streak", 0)
    ss.setdefault("best", 0)
    ss.setdefault("history", [])
    ss.setdefault("round", None)


def submit(guess: str):
    ss = st.session_state
    r = ss["round"]
    r["guess"] = guess
    ss["rounds"] += 1
    if guess == r["answer"]:
        ss["streak"] += 1
        ss["correct"] += 1
        pts = 10 + min(2 * (ss["streak"] - 1), 10)
    elif direction(guess) != "none" and direction(guess) == direction(r["answer"]):
        ss["streak"] = 0
        ss["dir_ok"] += 1
        pts = 3
    else:
        ss["streak"] = 0
        pts = 0
    ss["best"] = max(ss["best"], ss["streak"])
    ss["score"] += pts
    r["pts"] = pts
    t_kst = r["t"].tz_convert(KST)
    o, h, l, c = r["ohlc"]
    ss["history"].append({
        "시점(KST)": t_kst.strftime("%Y-%m-%d %H:%M"), "내 답": guess, "정답": r["answer"],
        "점수": pts, "시가": o, "고가": h, "저가": l, "종가": c,
    })


# ---------------------------------------------------------------- 화면
def main():
    init_state()
    ss = st.session_state
    if not DATA_PATH.exists():
        st.error("데이터 파일이 아직 없어요. GitHub의 '골드 데이터 받기' 작업을 먼저 실행해 주세요.")
        return
    df = load_data()

    with st.sidebar:
        st.header("설정")
        session = st.selectbox("시간대(한국 시간)", list(SESSIONS), key="session")
        show_ma = st.toggle("1분봉 60이평 보기", value=True)
        hide_date = st.toggle("날짜 숨기기", value=True)
        st.divider()
        if st.button("기록 처음부터", width="stretch"):
            for k in ["score", "rounds", "correct", "dir_ok", "streak", "best", "history", "round"]:
                ss.pop(k, None)
            st.rerun()
        st.caption(
            f"데이터: XAUUSD 1분봉 (Dukascopy, BID)\n\n"
            f"{df.index.min().tz_convert(KST):%Y-%m-%d} ~ {df.index.max().tz_convert(KST):%Y-%m-%d} · "
            f"{len(df):,}개\n\n버전 {APP_VERSION}"
        )

    st.markdown(f"#### 🥇 골드 15분봉 맞히기 <span style='font-size:.7rem;opacity:.6'>{APP_VERSION}</span>",
                unsafe_allow_html=True)
    acc = f"{ss['correct'] / ss['rounds'] * 100:.0f}%" if ss["rounds"] else "-"
    st.markdown(
        f"""<div class="score-row">
        <div class="score-box"><b>{ss['score']}</b><span>점수</span></div>
        <div class="score-box"><b>{ss['rounds']}</b><span>판</span></div>
        <div class="score-box"><b>{acc}</b><span>정답률</span></div>
        <div class="score-box"><b>🔥{ss['streak']}</b><span>연속 (최고 {ss['best']})</span></div>
        </div>""",
        unsafe_allow_html=True,
    )

    if ss["round"] is None:
        ss["round"] = new_round(df, session)
    r = ss["round"]
    t = r["t"]
    t_kst = t.tz_convert(KST)
    revealed = r["guess"] is not None
    when = f"{WEEKDAY_KO[t_kst.weekday()]}요일 {t_kst:%H:%M}" if hide_date else f"{t_kst:%Y-%m-%d}({WEEKDAY_KO[t_kst.weekday()]}) {t_kst:%H:%M}"
    st.markdown(f"**{when} (한국 시간)** 부터 시작하는 다음 15분봉은 어떤 모양일까요?")

    end = t + pd.Timedelta(minutes=15)
    past = df.loc[: t - pd.Timedelta(seconds=1)]
    shown_end = end if revealed else t
    view = df.loc[: shown_end - pd.Timedelta(seconds=1)]

    # 1분봉 (+60이평)
    m1 = view.loc[t - pd.Timedelta(minutes=90):]
    ma = df["close"].loc[: shown_end - pd.Timedelta(seconds=1)].rolling(60).mean() if show_ma else None
    show(chart(m1, "1분봉" + (" · 60이평" if show_ma else ""), 250, ma, t if revealed else None))
    # 5분봉
    m5 = resample(view.loc[t - pd.Timedelta(hours=3):], "5min")
    show(chart(m5, "5분봉", 210, None, t if revealed else None))
    # 30분봉 (진행 중인 봉 포함)
    m30 = resample(past.loc[t - pd.Timedelta(hours=12):], "30min")
    show(chart(m30, "30분봉 (지금 만들어지는 봉 포함)", 210))

    if not revealed:
        st.markdown(shape_legend_html(), unsafe_allow_html=True)
        guess = st.pills("모양 고르기", SHAPES, key=f"pick_{ss['rounds']}", label_visibility="collapsed")
        if st.button("정답 확인", type="primary", width="stretch", disabled=guess is None):
            submit(guess)
            st.rerun()
    else:
        o, h, l, c = r["ohlc"]
        ans, g, pts = r["answer"], r["guess"], r["pts"]
        if g == ans:
            cls, msg = "ok", f"✅ 정답! <b>{ans}</b> · +{pts}점"
        elif pts:
            cls, msg = "half", f"🟡 방향은 맞았어요. 정답은 <b>{ans}</b> · +{pts}점"
        else:
            cls, msg = "ng", f"❌ 정답은 <b>{ans}</b> (내 답: {g})"
        st.markdown(f'<div class="result {cls}">{msg}</div>', unsafe_allow_html=True)
        rng_ = h - l
        body = abs(c - o)
        st.markdown(
            f"""<div style="display:flex;gap:.9rem;align-items:center">
            {candle_svg(o, h, l, c, 52, 110)}
            <div style="font-size:.85rem;line-height:1.55">
            시가 {o:,.2f} · 종가 {c:,.2f}<br>고가 {h:,.2f} · 저가 {l:,.2f}<br>
            범위 {rng_:.2f} (평소 {r['avg_rng']:.2f}) · 몸통 {body / max(rng_, 1e-9) * 100:.0f}%<br>
            윗꼬리 {(h - max(o, c)):.2f} · 아랫꼬리 {(min(o, c) - l):.2f}</div></div>""",
            unsafe_allow_html=True,
        )
        st.caption("차트의 노란 칸이 정답 15분 동안의 실제 움직임이에요.")
        if st.button("다음 문제 ▶", type="primary", width="stretch"):
            ss["round"] = new_round(df, session)
            st.rerun()

    if ss["history"]:
        with st.expander("내 기록"):
            hist = pd.DataFrame(ss["history"])
            by = pd.DataFrame({
                "나온 횟수": hist.groupby("정답").size(),
                "맞힘": (hist["내 답"] == hist["정답"]).groupby(hist["정답"]).sum(),
            })
            by["정답률"] = (by["맞힘"] / by["나온 횟수"] * 100).round(0).astype(int).astype(str) + "%"
            st.markdown("**모양별 정답률**")
            st.dataframe(by.reindex([s for s in SHAPES if s in by.index]), width="stretch")
            st.markdown("**최근 기록**")
            st.dataframe(hist[["시점(KST)", "내 답", "정답", "점수"]].iloc[::-1].head(30),
                         width="stretch", hide_index=True)
            st.download_button("기록 CSV 내려받기", hist.to_csv(index=False).encode("utf-8-sig"),
                               file_name=f"gold15_game_{dt.date.today()}.csv", mime="text/csv",
                               width="stretch")

    with st.expander("모양은 어떻게 정해지나요?"):
        st.markdown(
            "- **도지**: 몸통이 전체 길이의 15% 이하\n"
            "- **윗꼬리 긴 봉**: 윗꼬리가 전체의 절반 이상, 아랫꼬리의 2배 이상\n"
            "- **아랫꼬리 긴 봉**: 아랫꼬리가 전체의 절반 이상, 윗꼬리의 2배 이상\n"
            "- **장대 양봉/음봉**: 몸통이 65% 이상이고, 길이가 직전 15분봉 20개 평균의 1.2배 이상\n"
            "- 나머지는 **양봉/음봉**\n\n"
            "점수: 모양 정답 +10점(연속 정답이면 +2점씩 더, 최대 +10), 방향만 맞으면 +3점."
        )


main()
