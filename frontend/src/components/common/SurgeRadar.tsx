import { useQuery } from "@tanstack/react-query";
import { stockApi, errMsg } from "../../api/client";
import { fmtPrice } from "./format";

/** 급등주 레이더 (서버 services/surge.py) — 오늘 강한 종목·주도 테마·신고가 돌파 + 신호별 과거 20거래일 성과. 표시 전용 (AI 매매에 안 씀) */
export default function SurgeRadar({ market }: { market: "KR" | "US" }) {
  const q = useQuery({
    queryKey: ["surge", market],
    queryFn: () => stockApi.surge(market).then((r) => r.data),
    staleTime: 5 * 60 * 1000,
    refetchInterval: (x) => (x.state.data?.refreshing ? 5000 : 10 * 60 * 1000),
  });
  if (q.isLoading) return <p style={{ color: "var(--text-muted)", fontSize: 13 }}>오늘 강한 종목을 찾는 중… (미국은 처음에 Yahoo 일봉을 받느라 30초~1분)</p>;
  if (q.error) return <p data-testid="surge-error" style={{ color: "var(--red)", fontSize: 13 }}>급등주 레이더 실패 — {errMsg(q.error)}</p>;
  const d = q.data;
  const pct = (v: number | null | undefined) => (v == null ? "-" : `${v > 0 ? "+" : ""}${v}%`);
  const col = (v: number | null | undefined) => (v == null ? "var(--text-muted)" : v > 0 ? "var(--green)" : v < 0 ? "var(--red)" : "var(--text-secondary)");
  return (
    <div data-testid="surge-radar" style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <p style={{ fontSize: 12, color: "var(--text-muted)" }}>
        기준일 {d.date} 종가 · 거래대금 {market === "KR" ? "10억 원" : "2천만 달러"} 이상 {d.universe.toLocaleString()}종목 ·
        각 신호 옆 숫자 = 과거에 그 신호가 뜬 다음 날 사서 20거래일 들고 있었을 때 시장 대비 평균 (수수료·세금 뺀 값)
      </p>
      {d.themes?.length > 0 && (
        <div className="card" data-testid="surge-themes">
          <p style={{ fontWeight: 700, fontSize: 14, marginBottom: 4 }}>주도 테마 (20일 평균 상승률 상위)</p>
          <p style={{ fontSize: 11.5, color: "var(--text-muted)", marginBottom: 10 }}>업종 흐름 보기용 — 테마 안 강한 종목을 산 경우 과거 평균은 시장과 거의 같았음</p>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(260px, 1fr))", gap: 8 }}>
            {d.themes.map((t: any) => (
              <div key={t.name} style={{ fontSize: 12.5, padding: "8px 10px", borderRadius: 8, background: "var(--bg-hover)" }}>
                <div style={{ display: "flex", justifyContent: "space-between", gap: 6 }}>
                  <strong>{t.name}</strong><span style={{ color: col(t.ret20), whiteSpace: "nowrap" }}>{pct(t.ret20)} · {t.members}종목</span>
                </div>
                <div style={{ color: "var(--text-muted)", marginTop: 3 }}>{t.leaders.map((x: any) => `${x.name} ${pct(x.ret20)}`).join(" · ")}</div>
              </div>
            ))}
          </div>
        </div>
      )}
      {d.signals.map((s: any) => {
        const good = s.stats.mean20 > 0.5;
        const bad = s.stats.mean20 < 0;
        return (
          <div key={s.key} className="card" data-testid={`surge-${s.key}`}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: 8, flexWrap: "wrap", alignItems: "baseline" }}>
              <p style={{ fontWeight: 700, fontSize: 14 }}>{s.label} <span style={{ fontWeight: 400, fontSize: 12, color: "var(--text-muted)" }}>오늘 {s.count}종목</span></p>
              <span data-testid="surge-stat" title={`${s.stats.period} · ${s.stats.n.toLocaleString()}건`} style={{
                fontSize: 12, padding: "3px 8px", borderRadius: 999, whiteSpace: "nowrap",
                color: bad ? "var(--red)" : good ? "var(--green)" : "var(--text-secondary)",
                background: `color-mix(in srgb, ${bad ? "var(--red)" : good ? "var(--green)" : "var(--text-muted)"} 10%, transparent)` }}>
                과거 20일 뒤 시장 대비 {pct(s.stats.mean20)} · 이긴 비율 {s.stats.hit}%{bad ? " — 따라 사면 손해였음" : good ? "" : " — 시장과 비슷"}
              </span>
            </div>
            <p style={{ fontSize: 11.5, color: "var(--text-muted)", margin: "4px 0 8px" }}>{s.desc} · 과거 {s.stats.period}, {s.stats.n.toLocaleString()}건</p>
            {s.items.length === 0 ? <p style={{ fontSize: 12, color: "var(--text-muted)" }}>오늘은 없음</p> : (
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(230px, 1fr))", gap: 6 }}>
                {s.items.map((x: any) => (
                  // 두 줄: 이름·가격 / 등락 — 한 줄에 다 넣으면 이름이 '아...'처럼 잘림
                  <div key={x.symbol} title={`${x.name} (${x.symbol})`} style={{
                    fontSize: 12.5, padding: "6px 8px", borderRadius: 6, border: "1px solid var(--border)", display: "flex", flexDirection: "column", gap: 2, minWidth: 0 }}>
                    <span style={{ display: "flex", justifyContent: "space-between", gap: 6, minWidth: 0 }}>
                      <strong data-testid="surge-item-name" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{x.name}</strong>
                      <span style={{ color: "var(--text-muted)", whiteSpace: "nowrap" }}>{fmtPrice(x.price, market)}</span>
                    </span>
                    <span style={{ whiteSpace: "nowrap", fontSize: 12 }}>
                      <span style={{ color: col(x.ret1) }}>{pct(x.ret1)}</span>
                      <span style={{ color: "var(--text-muted)" }}> · 20일 </span><span style={{ color: col(x.ret20) }}>{pct(x.ret20)}</span>
                      {x.vol_x != null && x.vol_x >= 2 && <span style={{ color: "var(--text-muted)" }}> · 거래량 {x.vol_x}배</span>}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
