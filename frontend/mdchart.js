// =====================================================================
// MDChart 1.07 — MT5 차트와 같은 모양으로 그리는 캔버스 차트 (Moodumdum 복습 앱)
// 기능: 캔들(MT5 색) · 단순 이동평균 10개 · 스토캐스틱 3개 · 틱 거래량 · 현재가 선
//       · 캔들 타이머 맹점선(강/중/약, 저항/지지, 글) · 맹점 띠 · 🧭 자리 · 진입/종료 점
//       · 오른쪽 10% 여백 · 끌어서 과거 보기(offset)
// 설정 출처: 사용자 MT5 프로필 '8' (chart02 = 1분봉, chart04 = 30분봉)
// 변경 이력
//   1.07  15분봉 게임용: 문제 봉 띠(band) · 내 예측 유령 캔들(ghost) · 화면 y → 가격(y2p) 돌려줌 · 테마 색(sep·tt·cntFg·cntBg)
//   1.06  캔들 카운터(cnt: 지금 봉 남은 시간) 캔들 창 맨 오른쪽 위
//   1.05  선 글(최대 손실 등)을 맨 왼쪽으로 - 최근 캔들 안 가림
//   1.04  점 더 작고(반지름 2.6) 더 투명(채움 18%) · 테두리 점선 · 번호는 고른 점(hl)에만
//   1.03  진입·종료 점 반투명 (캔들이 비쳐 보임) · 선 그리기(lv: 손절선·최대 손실선·보전선, 오른쪽 가격표)
//   1.02  고른 진입·종료 강조(hl: 가격·시각 점선 + 오른쪽 가격표) · '과거 보는 중' 글을 위쪽으로 (거래량과 안 겹침)
//   1.01  작은 차트용 (축 폭·글씨 크기 옵션 ax·fs) · 진입/종료 점 옆 순서 번호(n) · 15분봉 날짜 눈금
//   1.00  최초 (시안 0.1 을 앱용으로: offset, 맹점선·띠·자리, 숨김 가능한 거래량)
// =====================================================================
(function () {
  const ST = {
    bg: '#FFFFFF', fg: '#B0B0B0',
    upLine: '#0000FF', dnLine: '#FF4500', upBody: '#AFEEEE', dnBody: '#FFF5EE',
    bid: '#00CED1',
    ma: [[10, '#00CED1', 1], [20, '#000000', 2], [60, '#0000FF', 2], [120, '#FFA500', 2],
         [240, '#32CD32', 1], [5, '#FF0000', 2], [40, '#FF0000', 1], [80, '#FFA500', 1],
         [480, '#A9A9A9', 1], [960, '#A9A9A9', 1]],
    stoch: [[20, 10, 10, '#00CED1'], [10, 5, 5, '#00FFFF'], [5, 3, 3, '#E9967A']],
    stMain: '#32CD32', lvl: '#C0C0C0', volUp: '#008000', volDn: '#FF0000',
    ln: { 1: ['#E13250', '#0AA05F', 3], 2: ['#F0788C', '#3CBE82', 2], 3: ['#F8BEC8', '#A5DEC3', 1] },
    lnTx: { 1: ['#C81E3C', '#00824B'], 2: ['#D75069', '#1E9664'], 3: ['#D75069', '#1E9664'] },
    zone: [['#E2EEFF', '#F0F6FF'], ['#FFEAEE', '#FFF4F6']],
    qS: '#FCE4EE', qB: '#E2EEFC', qSH: '#C8466E', qSL: '#286EC8',
    dot: { buy: '#1565FF', sell: '#E8202A', out: '#111111' },
    sep: '#D0D0D0', tt: '#555555', cntFg: '#1F2A37', cntBg: '#FFFFFF', band: 'rgba(245,185,74,.22)', ghost: '#C98A12'
  };
  function sma(a, n) {
    const r = new Array(a.length).fill(null); let s = 0;
    for (let i = 0; i < a.length; i++) { s += a[i]; if (i >= n) s -= a[i - n]; if (i >= n - 1) r[i] = s / n; }
    return r;
  }
  function stoch(b, k, d, sl) {
    const n = b.length, hh = new Array(n), ll = new Array(n), K = new Array(n).fill(null), D = new Array(n).fill(null);
    for (let i = k - 1; i < n; i++) { let h = -1e9, l = 1e9; for (let j = i - k + 1; j <= i; j++) { if (b[j][2] > h) h = b[j][2]; if (b[j][3] < l) l = b[j][3]; } hh[i] = h; ll[i] = l; }
    for (let i = k + sl - 2; i < n; i++) { let a = 0, c = 0; for (let j = i - sl + 1; j <= i; j++) { a += b[j][4] - ll[j]; c += hh[j] - ll[j]; } K[i] = c === 0 ? 100 : 100 * a / c; }
    for (let i = k + sl + d - 3; i < n; i++) { let s = 0; for (let j = i - d + 1; j <= i; j++) s += K[j]; D[i] = s / d; }
    return [K, D];
  }
  function lnLabel(L, res) {
    const k = L[1], t = Math.floor(k / 1000), sc = Math.floor((k % 1000) / 10), ty = k % 10;
    if (ty === 2) return res ? '내 선 저항' : '내 선 지지';
    return `${ty === 1 ? '4H' : ty === 3 ? '1D' : '1H'} ${t === 1 ? '강' : t === 2 ? '중' : '약'} ${res ? '저항' : '지지'} ${sc}점`;
  }
  // spec: {bars, tf, digits, panes, heights, spacing, shiftPct, offset, ln, dots, bid, title, now}
  function draw(cv, spec) {
    const dpr = window.devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
    if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
    const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.fillStyle = ST.bg; g.fillRect(0, 0, W, H);
    const b = spec.bars; if (!b || !b.length) return { maxOff: 0 };
    const AX = spec.ax || 50, TB = spec.fs ? 13 : 15, PW = W - AX, sp = spec.spacing || 8, body = Math.max(1, Math.round(sp * 0.62) | 1);
    const right = PW * (1 - (spec.shiftPct ?? 10) / 100), nVis = Math.floor(right / sp) + 1;
    const maxOff = Math.max(0, b.length - 10), off = Math.min(Math.max(0, Math.round(spec.offset || 0)), maxOff);
    const last = b.length - 1 - off, i0 = Math.max(0, last - nVis + 1);
    const X = i => right - (last - i) * sp - sp / 2;
    let MP = null;
    const iOf = t => { if (t > b[last][0] && spec.tf) return last + Math.round((t - b[last][0]) / spec.tf); return idxOf(t); };
    const closes = b.map(x => x[4]);
    const hs = spec.heights, tot = hs.reduce((a, c) => a + c, 0), avail = H - TB;
    let y = 0; const panes = spec.panes.map((nm, k) => { const h = avail * hs[k] / tot; const p = { nm, y0: y, h }; y += h; return p; });
    const font = (spec.fs || 11) + 'px -apple-system,"Malgun Gothic",sans-serif'; g.font = font; g.textBaseline = 'middle';
    const dg = spec.digits ?? 2;
    panes.forEach((p, pi) => {
      g.save(); g.beginPath(); g.rect(0, p.y0, W, p.h); g.clip();
      if (pi > 0) { g.strokeStyle = ST.sep; g.lineWidth = 1; g.beginPath(); g.moveTo(0, p.y0 + .5); g.lineTo(W, p.y0 + .5); g.stroke(); }
      if (p.nm === 'main') drawMain(p); else if (p.nm === 'vol') drawVol(p); else drawSt(p, +p.nm.slice(2));
      g.restore();
    });
    g.fillStyle = ST.fg; g.textAlign = 'center';
    const step = Math.max(1, Math.round(64 / sp));
    for (let i = last; i >= i0; i -= step) {
      const d = new Date(b[i][0] * 1000);
      const s = (spec.tf >= 900 && d.getUTCHours() === 0 && d.getUTCMinutes() === 0) ? `${d.getUTCMonth() + 1}/${d.getUTCDate()}` : String(d.getUTCHours()).padStart(2, '0') + ':' + String(d.getUTCMinutes()).padStart(2, '0');
      g.fillText(s, X(i), H - TB / 2);
    }
    g.strokeStyle = ST.sep; g.beginPath(); g.moveTo(PW + .5, 0); g.lineTo(PW + .5, H - TB); g.stroke();
    if (off > 0 && !spec.noOffTxt) { g.fillStyle = '#888'; g.textAlign = 'right'; g.fillText('◀ 과거 (두 번 누르면 지금)', PW - 4, 9); }
    return { maxOff, y2p: y => MP ? MP.hi - (y - MP.y0) / MP.h * (MP.hi - MP.lo) : null, p2y: v => MP ? MP.y0 + (MP.hi - v) / (MP.hi - MP.lo) * MP.h : null };

    function idxOf(t) { let lo = 0, hi = b.length - 1; if (t < b[0][0]) return -1; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (b[m][0] <= t) lo = m; else hi = m - 1; } return lo; }
    function drawMain(p) {
      let lo = 1e9, hi = -1e9;
      for (let i = i0; i <= last; i++) { if (b[i][3] < lo) lo = b[i][3]; if (b[i][2] > hi) hi = b[i][2]; }
      const G = spec.ghost; if (G) { lo = Math.min(lo, G.l); hi = Math.max(hi, G.h); }
      const pad = (hi - lo) * 0.06 || 1; lo -= pad; hi += pad;
      const Y = v => p.y0 + (hi - v) / (hi - lo) * p.h;
      MP = { lo, hi, y0: p.y0, h: p.h };
      if (spec.band != null) { const bi = iOf(spec.band); if (bi >= i0 && bi <= last + 3) { g.fillStyle = ST.band; g.fillRect(X(bi) - sp / 2, p.y0, sp, p.h); } }
      if (G) {   // 1.07: 내 예측 유령 캔들 (반투명 점선, 실제 캔들이 그 위로 자람)
        const gi = iOf(G.t), xx = Math.round(X(gi)) + .5, bw = Math.max(3, body + 2);
        g.save(); g.globalAlpha = 0.85; g.strokeStyle = ST.ghost; g.lineWidth = 1.5; g.setLineDash([3, 2]);
        g.beginPath(); g.moveTo(xx, Y(G.h)); g.lineTo(xx, Y(G.l)); g.stroke();
        const y1 = Y(Math.max(G.o, G.c)), y2 = Y(Math.min(G.o, G.c));
        g.globalAlpha = 0.18; g.fillStyle = ST.ghost; g.fillRect(xx - bw / 2, y1, bw, Math.max(1, y2 - y1)); g.globalAlpha = 0.85;
        g.strokeRect(xx - bw / 2, y1, bw, Math.max(1, y2 - y1)); g.restore();
      }
      const L = spec.ln, mid = spec.bid || b[last][4];
      if (L) {
        (L.z || []).forEach((z, i) => {
          if (!(z[0] > 0 && z[1] > 0)) return;
          g.fillStyle = ST.zone[i][0]; g.fillRect(0, Math.min(Y(z[0]), Y(z[1])), PW, Math.abs(Y(z[0]) - Y(z[1])));
          if (z[2] > 0 && z[3] > 0) { g.fillStyle = ST.zone[i][1]; g.fillRect(0, Math.min(Y(z[2]), Y(z[3])), PW, Math.abs(Y(z[2]) - Y(z[3]))); }
        });
        const q = L.q;
        if (q && q[0] === 1 && q[1] > 0) {
          const o = L.off || 0, qi = idxOf(q[1] + o), qx = qi < 0 ? 0 : Math.max(0, X(qi));
          if (q[2] > 0 && q[3] > 0) { g.fillStyle = ST.qS; g.fillRect(qx, Math.min(Y(q[2]), Y(q[3])), PW - qx, Math.abs(Y(q[2]) - Y(q[3]))); }
          if (q[4] > 0 && q[5] > 0) { g.fillStyle = ST.qB; g.fillRect(qx, Math.min(Y(q[4]), Y(q[5])), PW - qx, Math.abs(Y(q[4]) - Y(q[5]))); }
          [[q[6], q[7], ST.qSH], [q[8], q[9], ST.qSL]].forEach(([pp, tt, c]) => {
            if (!(pp > 0 && tt > 0)) return; const si = idxOf(tt + o), sx = si < 0 ? 0 : Math.max(0, X(si));
            g.strokeStyle = c; g.lineWidth = 2; g.beginPath(); g.moveTo(sx, Y(pp)); g.lineTo(PW, Y(pp)); g.stroke();
          });
        }
        if ((L.sh ?? 2) > 0) (L.l || []).forEach(ln => {
          const pr = ln[0], t = Math.floor(ln[1] / 1000), res = pr > mid, c = ST.ln[t] || ST.ln[3], yy = Math.round(Y(pr)) + .5;
          if (yy < p.y0 - 2 || yy > p.y0 + p.h + 2) return;
          g.strokeStyle = res ? c[0] : c[1]; g.lineWidth = c[2]; g.setLineDash(t <= 2 ? [] : [1, 2]);
          g.beginPath(); g.moveTo(0, yy); g.lineTo(PW, yy); g.stroke(); g.setLineDash([]);
          if ((L.sh ?? 2) >= 2) { g.fillStyle = (ST.lnTx[t] || ST.lnTx[3])[res ? 0 : 1]; g.textAlign = 'left'; g.font = `bold ${t === 1 ? 12 : 11}px "Malgun Gothic",sans-serif`; g.fillText(lnLabel(ln, res), 3, yy - 8); g.font = font; }
        });
      }
      ST.ma.forEach(([n, col, w]) => {
        const m = sma(closes, n); g.strokeStyle = col; g.lineWidth = w; g.beginPath(); let st = false;
        for (let i = i0; i <= last; i++) { if (m[i] == null) continue; const xx = X(i), yy = Y(m[i]); st ? g.lineTo(xx, yy) : g.moveTo(xx, yy); st = true; }
        g.stroke();
      });
      for (let i = i0; i <= last; i++) {
        const [, o, h, l, c] = b[i], up = c >= o, xx = Math.round(X(i)) + .5;
        g.strokeStyle = up ? ST.upLine : ST.dnLine; g.lineWidth = 1;
        g.beginPath(); g.moveTo(xx, Y(h)); g.lineTo(xx, Y(l)); g.stroke();
        const y1 = Math.round(Y(Math.max(o, c))), y2 = Math.round(Y(Math.min(o, c))), bx = Math.round(xx - body / 2);
        g.fillStyle = up ? ST.upBody : ST.dnBody; g.fillRect(bx, y1, body, Math.max(1, y2 - y1));
        g.strokeRect(bx + .5, y1 + .5, body - 1, Math.max(0, y2 - y1));
      }
      (spec.dots || []).forEach(d => {
        const i = idxOf(d.t); if (i < i0 || i > last) return;
        g.beginPath(); g.arc(X(i), Y(d.p), 2.6, 0, Math.PI * 2);   // 1.04: 작고 투명 · 점선 테두리 (캔들 안 가림)
        g.globalAlpha = 0.18; g.fillStyle = ST.dot[d.kind]; g.fill(); g.globalAlpha = 0.75; g.lineWidth = 1; g.setLineDash([1.5, 1.5]); g.strokeStyle = ST.dot[d.kind]; g.stroke(); g.setLineDash([]); g.globalAlpha = 1;
        if (d.n) { g.font = 'bold 10px sans-serif'; g.textAlign = 'left'; g.lineWidth = 3; g.strokeStyle = '#FFFFFF';
          const tx = X(i) + 5, ty = Y(d.p) + (d.kind === 'out' ? 7 : -7); g.strokeText(String(d.n), tx, ty); g.fillStyle = ST.dot[d.kind]; g.fillText(String(d.n), tx, ty); g.font = font; }
      });
      (spec.lv || []).forEach(v => {   // 1.03: 손절선·최대 손실선·보전선
        const yy = Math.round(Y(v.p)) + .5; if (yy < p.y0 || yy > p.y0 + p.h) return;
        g.strokeStyle = v.c; g.lineWidth = v.w || 1.5; g.setLineDash(v.dash || []);
        g.beginPath(); g.moveTo(0, yy); g.lineTo(PW, yy); g.stroke(); g.setLineDash([]);
        g.fillStyle = v.c; g.textAlign = 'left'; g.font = 'bold ' + (spec.fs || 11) + 'px "Malgun Gothic",sans-serif';
        if (v.t) g.fillText(v.t, 3, yy - 7);   // 1.05: 글은 맨 왼쪽 (최근 캔들 안 가림)
        g.fillRect(PW + 1, yy - 7, AX - 1, 14); g.fillStyle = '#FFFFFF'; g.textAlign = 'left'; g.fillText(v.p.toFixed(dg), PW + 3, yy); g.font = font;
      });
      if (spec.hl) {   // 고른 진입·종료: 가격 가로 점선 + 시각 세로 점선 + 오른쪽 가격표
        const d = spec.hl, i = idxOf(d.t);
        if (i >= i0 && i <= last) {
          const xx = X(i), yy = Math.round(Y(d.p)) + .5, c = ST.dot[d.kind];
          g.strokeStyle = c; g.lineWidth = 1; g.setLineDash([4, 3]);
          g.beginPath(); g.moveTo(0, yy); g.lineTo(PW, yy); g.moveTo(xx, p.y0); g.lineTo(xx, p.y0 + p.h); g.stroke(); g.setLineDash([]);
          g.beginPath(); g.arc(xx, Y(d.p), 6, 0, Math.PI * 2); g.lineWidth = 2; g.stroke();
          if (d.no) { g.font = 'bold 12px sans-serif'; g.textAlign = 'left'; g.lineWidth = 3; g.strokeStyle = '#FFFFFF'; g.strokeText(String(d.no), xx + 8, Y(d.p) - 9); g.fillStyle = c; g.fillText(String(d.no), xx + 8, Y(d.p) - 9); }
          g.fillStyle = c; g.fillRect(PW + 1, yy - 8, AX - 1, 16); g.fillStyle = '#FFFFFF'; g.textAlign = 'left'; g.font = 'bold ' + (spec.fs || 11) + 'px sans-serif';
          g.fillText(d.p.toFixed(dg), PW + 3, yy); g.font = font;
        }
      }
      g.fillStyle = ST.fg; g.textAlign = 'left';
      const raw = (hi - lo) / 6, mag = Math.pow(10, Math.floor(Math.log10(raw))), stp = [1, 2, 2.5, 5, 10].map(k => k * mag).find(s => s >= raw);
      const by = spec.bid ? Y(spec.bid) : -99, hy = spec.hl ? Y(spec.hl.p) : -99;
      for (let v = Math.ceil(lo / stp) * stp; v < hi; v += stp) { const yy = Y(v); if (Math.abs(yy - by) < 12 || Math.abs(yy - hy) < 14) continue; g.fillText(v.toFixed(dg), PW + 4, yy); }
      if (spec.bid && off === 0) {
        const yy = Math.round(by) + .5; g.strokeStyle = ST.bid; g.lineWidth = 1; g.beginPath(); g.moveTo(0, yy); g.lineTo(PW, yy); g.stroke();
        g.fillStyle = ST.bid; g.fillRect(PW + 1, yy - 7, AX - 1, 14); g.fillStyle = '#FFFFFF'; g.fillText(spec.bid.toFixed(dg), PW + 3, yy);
      }
      if (spec.cnt) {   // 1.06: 캔들 카운터 - 맨 오른쪽 위
        g.font = 'bold ' + ((spec.fs || 11) + 1) + 'px sans-serif'; g.textAlign = 'right';
        g.lineWidth = 3; g.strokeStyle = ST.cntBg; g.strokeText(spec.cnt, PW - 4, p.y0 + 10);   // 바탕 없이 흰 테두리 글씨 (캔들 안 가림)
        g.fillStyle = ST.cntFg; g.fillText(spec.cnt, PW - 4, p.y0 + 10); g.font = font;
      }
      if (spec.title) { g.fillStyle = ST.tt; g.textAlign = 'left'; g.font = 'bold 11px sans-serif'; g.fillText(spec.title, 4, p.y0 + 9); g.font = font; }
    }
    function drawSt(p, k) {
      const [kk, dd, sl, sc] = ST.stoch[k], [K, D] = stoch(b, kk, dd, sl);
      const Y = v => p.y0 + 2 + (100 - v) / 100 * (p.h - 4);
      g.strokeStyle = ST.lvl; g.lineWidth = 1; g.setLineDash([3, 3]);
      [20, 80].forEach(v => { g.beginPath(); g.moveTo(0, Y(v)); g.lineTo(PW, Y(v)); g.stroke(); }); g.setLineDash([]);
      line(K, ST.stMain, 2, Y); g.setLineDash([2, 2]); line(D, sc, 1, Y); g.setLineDash([]);
      g.fillStyle = ST.fg; g.textAlign = 'left'; g.fillText(`Stoch(${kk},${dd},${sl})`, 4, p.y0 + 8);
    }
    function drawVol(p) {
      let mx = 0; for (let i = i0; i <= last; i++) mx = Math.max(mx, b[i][5] || 0);
      if (mx) for (let i = i0; i <= last; i++) {
        const v = b[i][5]; if (v == null) continue;
        const up = i === 0 || v >= (b[i - 1][5] || 0), hh = v / mx * (p.h - 6), xx = Math.round(X(i) - body / 2);
        g.fillStyle = up ? ST.volUp : ST.volDn; g.fillRect(xx, p.y0 + p.h - hh, body, hh);
      }
      g.fillStyle = ST.fg; g.textAlign = 'left'; g.fillText('Volumes', 4, p.y0 + 8);
    }
    function line(a, col, w, Y) {
      g.strokeStyle = col; g.lineWidth = w; g.beginPath(); let st = false;
      for (let i = i0; i <= last; i++) { if (a[i] == null) continue; st ? g.lineTo(X(i), Y(a[i])) : g.moveTo(X(i), Y(a[i])); st = true; }
      g.stroke();
    }
  }
  window.MDChart = { draw, ST };
})();
