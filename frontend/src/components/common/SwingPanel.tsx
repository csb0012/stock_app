import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { marketApi, errMsg } from "../../api/client";
import FetchStatus from "./FetchStatus";

const sgn = (v: number | null | undefined) => (v == null ? "-" : `${v >= 0 ? "+" : ""}${v.toFixed(1)}%`);
const SHOW = 6;

/** 한 종목: 지금·장중 고가/저가 → 고점(저점) 대비 + 반전 표시 + 이유 후보(시장·테마) + 오늘 뉴스 */
function SwingRow({ x, market }: { x: any; market: "KR" | "US" }) {
  const drop = x.kind === "급락";
  const c = drop ? "var(--red)" : "var(--green)";
  const won = (v: number) => (market === "KR" ? `${Math.round(v).toLocaleString()}원` : `$${v.toFixed(2)}`);
  return (
    <li data-testid="swing-row" style={{ padding: "8px 0", borderBottom: "1px solid var(--border)", listStyle: "none", minWidth: 0 }}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 8, alignItems: "baseline", flexWrap: "wrap" }}>
        <span style={{ fontWeight: 600, fontSize: 13 }}>
          {x.name}
          {x.turn && <span data-testid="swing-turn" className="badge" style={{ marginLeft: 6, fontSize: 10.5, color: c, background: `color-mix(in srgb, ${c} 10%, transparent)` }}>{x.turn}</span>}
        </span>
        <span style={{ fontSize: 12, fontVariantNumeric: "tabular-nums" }}>
          {won(x.price)} <strong style={{ color: x.change_rate >= 0 ? "var(--green)" : "var(--red)" }}>{sgn(x.change_rate)}</strong>
        </span>
      </div>
      <div data-testid="swing-path" style={{ fontSize: 11.5, color: "var(--text-secondary)", marginTop: 2 }}>
        {drop
          ? <>장중 {sgn(x.high_rate)}까지 → 지금 {sgn(x.change_rate)} · <strong style={{ color: c }}>고점 대비 {sgn(x.from_high)}</strong></>
          : <>장중 {sgn(x.low_rate)}까지 → 지금 {sgn(x.change_rate)} · <strong style={{ color: c }}>저점 대비 {sgn(x.from_low)}</strong></>}
      </div>
      {x.reasons?.length > 0 && (
        <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 2 }}>{x.reasons.join(" · ")}</div>
      )}
      {x.news?.length > 0 && (
        <ul style={{ margin: "3px 0 0 14px", fontSize: 11.5 }}>
          {x.news.map((n: any) => (
            <li key={n.title} data-testid="swing-news" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              {n.url ? <a href={n.url} target="_blank" rel="noopener noreferrer" style={{ color: "var(--accent)" }}>{n.title}</a> : n.title}
              {n.press && <span style={{ color: "var(--text-muted)" }}> · {n.press}</span>}
            </li>
          ))}
        </ul>
      )}
      {x.news_error && <div style={{ fontSize: 10.5, color: "var(--yellow)", marginTop: 2 }}>⚠ {x.news_error}</div>}
    </li>
  );
}

function SwingList({ title, rows, market, color }: { title: string; rows: any[]; market: "KR" | "US"; color: string }) {
  const [all, setAll] = useState(false);
  return (
    <div style={{ minWidth: 0 }}>
      <h3 style={{ fontSize: 12.5, fontWeight: 700, color, marginBottom: 2 }}>{title} <span style={{ color: "var(--text-muted)", fontWeight: 400 }}>{rows.length}종목</span></h3>
      {rows.length === 0 ? <p style={{ fontSize: 12, color: "var(--text-muted)", padding: "8px 0" }}>없음</p> : (
        <ul style={{ margin: 0, padding: 0 }}>
          {(all ? rows : rows.slice(0, SHOW)).map((x) => <SwingRow key={x.symbol} x={x} market={market} />)}
        </ul>
      )}
      {rows.length > SHOW && (
        <button onClick={() => setAll(!all)} style={{ background: "none", border: "none", padding: "6px 0", color: "var(--accent)", fontSize: 11.5, cursor: "pointer" }}>
          {all ? "접기" : `${rows.length - SHOW}종목 더 보기`}
        </button>
      )}
    </div>
  );
}

/** 대시보드: 장중 급변 — 고점 대비 급락·저점 대비 급등 종목과 이유 후보 (서버 services/swing.py, 표시 전용) */
export default function SwingPanel() {
  const [market, setMarket] = useState<"KR" | "US">("KR");
  const q = useQuery({
    queryKey: ["market-swing", market],
    queryFn: () => marketApi.swing(market).then((r) => r.data),
    refetchInterval: 60_000,
    refetchIntervalInBackground: false,
  });
  const d = q.data;
  return (
    <section className="card" data-testid="swing-panel" style={{ marginBottom: 20, padding: "14px 16px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap", marginBottom: 8 }}>
        <h2 style={{ fontSize: 13, fontWeight: 700 }}>
          장중 급변 <span style={{ fontWeight: 400, color: "var(--text-muted)", fontSize: 11 }}>· 오늘 고점에서 {d?.rules?.swing ?? 4}% 넘게 밀렸거나 저점에서 그만큼 오른 종목 + 이유 후보</span>
        </h2>
        <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
          {d && <FetchStatus updatedAt={d.updated_at} fetching={q.isFetching || d.refreshing} error={d.refresh_error} />}
          {(["KR", "US"] as const).map((m) => (
            <button key={m} data-testid={`swing-${m}`} onClick={() => setMarket(m)} className={market === m ? "btn btn-primary" : "btn"}
              style={{ padding: "3px 10px", fontSize: 12 }}>{m === "KR" ? "국내" : "미국"}</button>
          ))}
        </div>
      </div>
      {q.isLoading && <p style={{ fontSize: 12, color: "var(--text-muted)" }}>{market === "KR" ? "거래대금·등락률 상위 종목 시세 받는 중…" : "미국 종목 일봉 받는 중…"}</p>}
      {q.error && <p style={{ fontSize: 12, color: "var(--red)" }}>{errMsg(q.error)}</p>}
      {d && (
        <>
          <p data-testid="swing-indices" style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 8 }}>
            {d.indices.map((i: any) => (
              <span key={i.key} style={{ marginRight: 14, whiteSpace: "nowrap" }}>
                <strong>{i.name}</strong> 지금 <span style={{ color: i.change_rate >= 0 ? "var(--green)" : "var(--red)" }}>{sgn(i.change_rate)}</span>
                <span style={{ color: "var(--text-muted)" }}> (장중 {sgn(i.low_rate)} ~ {sgn(i.high_rate)}, 고점 대비 {sgn(i.from_high)})</span>
              </span>
            ))}
            <span style={{ color: "var(--text-muted)", fontSize: 11 }}>{d.as_of} 기준 · {d.checked}종목 확인</span>
          </p>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 16 }}>
            <SwingList title="▼ 고점 대비 급락" rows={d.drops} market={market} color="var(--red)" />
            <SwingList title="▲ 저점 대비 급등" rows={d.pops} market={market} color="var(--green)" />
          </div>
          <p style={{ fontSize: 10.5, color: "var(--text-muted)", marginTop: 8 }}>
            이유는 후보일 뿐 확정 원인이 아님 — 시장 전체가 같이 움직였는지(지수 고점·저점 대비), 같은 테마가 같이 움직였는지, 그 종목 오늘 뉴스 제목.
            {market === "KR" ? " 국내: KIS 거래대금·등락률 상위 종목, 거래대금 큰 순, 1분마다 갱신." : " 미국: 앱 추천·대시보드 종목, Yahoo 일봉(정규장 중 15분 지연) — 한국 낮엔 지난 거래일."}
            {" "}AI 매매 판단에는 쓰지 않음.
          </p>
        </>
      )}
    </section>
  );
}
