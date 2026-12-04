import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronUp } from "lucide-react";
import { marketApi, errMsg } from "../../api/client";
import FetchStatus from "./FetchStatus";

const COLOR: Record<string, string> = { "상승 추세": "var(--green)", "상승 압박": "var(--yellow)", "하락 추세": "var(--red)" };

export function useRegime() {
  return useQuery({
    queryKey: ["market-regime"],
    queryFn: () => marketApi.regime().then((r) => r.data),
    staleTime: 30 * 60 * 1000,
  });
}

const sgn = (v: number | null | undefined) => (v == null ? "-" : `${v >= 0 ? "+" : ""}${v.toFixed(1)}%`);

const away = (v: number | null | undefined, line: string) =>
  v == null ? null : `${line}보다 ${Math.abs(v).toFixed(1)}% ${v >= 0 ? "위" : "아래"}`;

/** 지수 한 줄 쉬운 설명: 지금 위치 + 매도 흔적 + 과거 이 상태 성적 */
export function explain(x: any): string {
  const parts = [
    [away(x.vs_ma200, "200일선"), away(x.vs_ma50, "50일선")].filter(Boolean).join(", "),
    x.ma200_up == null ? null : `큰 흐름(200일선)은 ${x.ma200_up ? "아직 오르는 중" : "내리는 중"}`,
    x.dist_days == null ? null : `최근 25거래일 중 매도 흔적(분산일) ${x.dist_days}일${x.dist_days >= 5 ? " — 많음" : ""}`,
    x.days_in_state ? `이 상태 ${x.days_in_state}거래일째` : null,
  ].filter(Boolean);
  const v = x.validation?.find((r: any) => r.state === x.state);
  const past = v?.up_rate != null && v.base_up_rate != null
    ? ` ${x.period?.[0]?.slice(0, 4) ?? "과거"}년 이후 이 상태에서 20거래일 뒤 오른 비율 ${v.up_rate}% (평소 ${v.base_up_rate}%${v.avg_ret != null ? `, 평균 ${sgn(v.avg_ret)}` : ""}).`
    : "";
  return `${parts.join(" · ")}. ${x.advice ? `${x.advice}.` : ""}${past}`;
}

const ACTION_COLOR: Record<string, string> = { "매수": "var(--green)", "분할 매수": "var(--accent)", "관망": "var(--text-muted)" };
const money = (v: number, cur: string) => (cur === "KRW" ? `${Math.round(v).toLocaleString()}원` : `$${v.toFixed(2)}`);

/** 지수 ETF 추천 한 줄: 매수 / 분할 매수 / 관망 + 추천 매수가 (서버 market_regime.etf_advice) */
function EtfAdvice({ a }: { a: any }) {
  const c = ACTION_COLOR[a.action] || "var(--text-secondary)";
  return (
    <div data-testid="etf-advice" style={{ marginTop: 3, marginLeft: 10, paddingLeft: 9, borderLeft: `2px solid ${c}` }}>
      <p>
        <span style={{ color: "var(--text-muted)" }}>ETF 추천 · {a.name} ({a.symbol}) </span>
        <strong data-testid="etf-action" style={{ color: c }}>{a.headline}</strong>
        {a.buy_price != null && (
          <span> · 추천 매수가 <strong data-testid="etf-price">{money(a.buy_price, a.currency)}</strong> 근처
            <span style={{ color: "var(--text-muted)" }}> ({a.price_date} 종가)</span></span>
        )}
      </p>
      <ul style={{ margin: "2px 0 0 16px", fontSize: 11, color: "var(--text-muted)" }}>
        {a.reasons.map((r: string) => <li key={r}>{r}</li>)}
        <li>{a.buy_note}</li>
      </ul>
    </div>
  );
}

/** 대시보드: 지수별 시장 상태 (CAN SLIM 'M') + 상태별 과거 검증 */
export default function MarketRegimePanel() {
  const { data, error, isLoading, isFetching } = useRegime();
  const [open, setOpen] = useState(false);
  const items: any[] = data ? Object.values(data.items || {}) : [];
  return (
    <section className="card" data-testid="market-regime" style={{ marginBottom: 20, padding: "14px 16px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap", marginBottom: 10 }}>
        <h2 style={{ fontSize: 13, fontWeight: 700 }}>
          시장 상태 <span style={{ fontWeight: 400, color: "var(--text-muted)", fontSize: 11 }}>· 지수 추세(50·200일선) + 매도 흔적(분산일) — 개별 종목 신호를 믿을 만한 장인지</span>
        </h2>
        {data && <FetchStatus updatedAt={data.updated_at} fetching={isFetching || data.refreshing} error={data.refresh_error} />}
      </div>
      {isLoading && <p style={{ fontSize: 12, color: "var(--text-muted)" }}>지수 5년치로 계산 중…</p>}
      {error && <p style={{ fontSize: 12, color: "var(--red)" }}>{errMsg(error)}</p>}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 8 }}>
        {items.map((x) => (
          <div key={x.key} style={{ border: "1px solid var(--border)", borderRadius: 8, padding: "9px 11px", minWidth: 0 }} title={x.error || x.advice}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: 6 }}>
              <span style={{ fontWeight: 600, fontSize: 13 }}>{x.name}</span>
              {x.error ? <span style={{ color: "var(--red)", fontSize: 11 }}>조회 실패</span>
                : <span style={{ color: COLOR[x.state], fontWeight: 700, fontSize: 13 }}>{x.state}</span>}
            </div>
            {!x.error && (
              <div style={{ fontSize: 11, color: "var(--text-secondary)", marginTop: 3, display: "flex", gap: 8, flexWrap: "wrap" }}>
                <span>50일선 {sgn(x.vs_ma50)}</span>
                <span>200일선 {sgn(x.vs_ma200)}{x.ma200_up ? " ↗" : " ↘"}</span>
                {x.dist_days != null && <span style={{ color: x.dist_days >= 5 ? "var(--yellow)" : undefined }}>분산일 {x.dist_days}</span>}
                <span style={{ color: "var(--text-muted)" }}>{x.days_in_state}일째</span>
              </div>
            )}
            {x.stale && <div style={{ fontSize: 10.5, color: "var(--yellow)", marginTop: 2 }}>⚠ {x.stale}</div>}
          </div>
        ))}
      </div>
      {items.some((x) => !x.error) && (
        <div data-testid="regime-explain" style={{
          marginTop: 10, padding: "10px 12px", borderRadius: 8, fontSize: 12, lineHeight: 1.65, color: "var(--text-secondary)",
          border: "1px solid color-mix(in srgb, var(--accent) 25%, transparent)", background: "color-mix(in srgb, var(--accent) 4%, transparent)",
        }}>
          {items.filter((x) => !x.error).map((x) => (
            <div key={x.key} data-testid="regime-explain-row" style={{ marginBottom: 8 }}>
              <p><strong style={{ color: COLOR[x.state] }}>{x.name} — {x.state}</strong> · {explain(x)}</p>
              {x.etf && <EtfAdvice a={x.etf} />}
            </div>
          ))}
          <p style={{ marginTop: 6, fontSize: 11, color: "var(--text-muted)" }}>
            읽는 법: <strong>50일선</strong> = 최근 약 2달 반 평균 가격(단기 흐름), <strong>200일선</strong> = 최근 약 10달 평균 가격(큰 흐름, ↗ 오르는 중 / ↘ 내리는 중).
            {" "}<strong>분산일</strong> = 최근 25거래일 중 지수가 0.2% 넘게 빠지면서 거래량은 전날보다 많았던 날 — 큰손이 파는 흔적, 5일 이상이면 주의.
            {" "}<strong>상승 추세</strong> = 지수 &gt; 50일선 &gt; 200일선, 200일선 오르는 중, 분산일 4일 이하 · <strong>하락 추세</strong> = 지수가 200일선 아래 · 그 사이는 <strong>상승 압박</strong>.
            {" "}AI 모의투자·KIS 에서는 AI 종목 매매(반반의 AI 쪽 포함)가 이 상태로 종목 비중 상한을 정합니다(상승 추세 100% · 상승 압박 60% · 하락 추세 30%) — 지수 ETF 부분과 장기 AI 는 줄이지 않습니다(20년 검증 그대로).
          </p>
        </div>
      )}
      {items.length > 0 && (
        <button onClick={() => setOpen(!open)} style={{ display: "flex", alignItems: "center", gap: 4, marginTop: 8, background: "none", border: "none", padding: 0, cursor: "pointer", color: "var(--accent)", fontSize: 11.5 }}>
          {open ? <ChevronUp size={12} /> : <ChevronDown size={12} />} 상태별 과거 성과 (이 기준이 실제로 의미가 있었나)
        </button>
      )}
      {open && (
        <div style={{ overflowX: "auto", marginTop: 8 }}>
          <table className="data-table">
            <thead>
              <tr><th>지수</th><th>상태</th><th className="num">날짜 수</th><th className="num">20거래일 뒤 오른 비율</th><th className="num">평균 수익률</th><th className="num">전체 평균(기준)</th></tr>
            </thead>
            <tbody>
              {items.filter((x) => !x.error).flatMap((x) => x.validation.map((v: any) => (
                <tr key={`${x.key}-${v.state}`}>
                  <td>{x.name}</td>
                  <td style={{ color: COLOR[v.state] }}>{v.state}{v.state === x.state ? " ◀ 지금" : ""}</td>
                  <td className="num">{v.n}</td>
                  <td className="num">{v.up_rate == null ? "-" : `${v.up_rate}%`}</td>
                  <td className="num">{v.avg_ret == null ? "-" : sgn(v.avg_ret)}</td>
                  <td className="num" style={{ color: "var(--text-muted)" }}>{v.base_up_rate == null ? "-" : `${v.base_up_rate}%`}</td>
                </tr>
              )))}
            </tbody>
          </table>
          <p style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 6 }}>
            기간: {items.filter((x) => !x.error).map((x) => `${x.name} ${x.period?.join("~")}`).join(" · ")} (Yahoo 일봉, 2000년부터). 분산일 = 최근 25거래일 중 0.2% 이상 하락 + 거래량 증가한 날 (IBD 방식).
            과거 경향일 뿐 앞으로도 같다는 보장은 없음.
          </p>
        </div>
      )}
    </section>
  );
}

/** 추천·관심종목 화면 위 경고: 그 시장 지수가 하락 추세/상승 압박이면 */
export function RegimeWarning({ market }: { market: "KR" | "US" }) {
  const { data } = useRegime();
  if (!data) return null;
  const keys = market === "KR" ? ["KOSPI", "KOSDAQ"] : ["SPX", "NASDAQ"];
  const bad = keys.map((k) => data.items?.[k]).filter((x: any) => x && !x.error && x.state !== "상승 추세");
  if (!bad.length) return null;
  const worst = bad.find((x: any) => x.state === "하락 추세") || bad[0];
  const v = worst.validation?.find((r: any) => r.state === worst.state);
  return (
    <p data-testid="regime-warning" style={{
      fontSize: 12, marginBottom: 12, padding: "8px 12px", borderRadius: 8,
      background: `color-mix(in srgb, ${COLOR[worst.state]} 9%, transparent)`, color: "var(--text-secondary)",
    }}>
      <strong style={{ color: COLOR[worst.state] }}>⚠ {bad.map((x: any) => `${x.name} ${x.state}`).join(" · ")}</strong> — {worst.advice}
      {v?.up_rate != null && <span style={{ color: "var(--text-muted)" }}> (과거 이 상태에서 20거래일 뒤 {worst.name} 오른 비율 {v.up_rate}%, 평소 {v.base_up_rate}%)</span>}
    </p>
  );
}
