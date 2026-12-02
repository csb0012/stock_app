/** 운용 방식 한 줄 (KIS 모의투자 · AI 모의투자 화면 공통) — 서버 pe.strategy_view 응답 */
export default function StrategyLine({ st, maxOrder }: { st: any; maxOrder?: string }) {
  const r = st.rotation;
  const lg = st.long;
  return (
    <span data-testid="strategy-line" style={{ fontSize: 12.5, lineHeight: 1.6 }}>
      <span className="badge badge-neutral" style={{ fontSize: 11, marginRight: 6 }}>운용 방식</span>
      <strong>{st.label}</strong>{st.is_default ? " (기본)" : ""}
      {st.core && <span style={{ color: "var(--text-muted)" }}> — {st.core.name}({st.core.symbol}) {st.core.share}% 계속 보유 (손절·목표가 없음)</span>}
      {r && <span style={{ color: "var(--text-muted)" }}> · AI 쪽 상위 {r.max_positions}종목 {r.max_hold}거래일 교체 · 손절 {r.stop_pct}%</span>}
      {lg && <span data-testid="strategy-long" style={{ color: "var(--text-muted)" }}> · 장기 AI: 장기 순위({lg.factors.join("·")}) 상위 {lg.top}종목 보유,
        {" "}{lg.keep}위 밖으로 밀리면 교체 · 손절·목표가·보유일 없음</span>}
      {st.core && maxOrder && <span style={{ color: "var(--text-muted)" }}> · ETF 는 1회 매수 한도({maxOrder})씩 나눠 삼</span>}
    </span>
  );
}

