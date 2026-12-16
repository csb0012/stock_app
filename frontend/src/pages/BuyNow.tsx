import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { buyNowApi, errMsg } from "../api/client";
import FetchStatus from "../components/common/FetchStatus";
import ChangeTag from "../components/common/ChangeTag";
import WatchButton from "../components/common/WatchButton";
import { fmtPrice } from "../components/common/format";

/** 매수 추천 (사용자 요청 2026-12-16) — 장중 AI 판단(AI 모의투자·KIS 모의투자와 같은 함수)으로 지금 살 만한 종목 + 적정가.
 *  위: 운용 방식 기본값(검증으로 고른 방식)이 빈 계좌로 지금 사는 종목 / 아래: 단기 AI 점수 매수 조건 통과 종목(참고용) */

const STATUS_COLOR: Record<string, string> = {
  buy: "var(--green)", limit: "var(--accent)", chase: "var(--yellow)", falling: "var(--red)",
};

function loadMarket(): "KR" | "US" {
  try { return localStorage.getItem("buy-market") === "US" ? "US" : "KR"; } catch { return "KR"; }
}

function hhmm(iso?: string | null) {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });
}

function Status({ s, confirmed, intraday }: { s: any; confirmed: boolean; intraday: boolean }) {
  const c = STATUS_COLOR[s?.key] || "var(--text-secondary)";
  return (
    <span style={{ display: "inline-flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
      <span className="badge" data-testid="buy-status" style={{ background: `color-mix(in srgb, ${c} 14%, transparent)`, color: c, fontWeight: 700 }}>
        {s?.label}
      </span>
      {intraday && !confirmed && (
        <span className="badge badge-neutral" title="장중 판단은 두 번 연속(10분 간격) 통과해야 확인됨 — 잠깐 튄 가격 하나로 추천하지 않게">확인 중</span>
      )}
    </span>
  );
}

function Levels({ it, market }: { it: any; market: string }) {
  const lv = it.levels || {};
  const box = (bg: string): React.CSSProperties => ({ background: `color-mix(in srgb, ${bg} 7%, transparent)`, borderRadius: 7, padding: "6px 8px", minWidth: 0 });
  const stop = it.rule_stop, target = it.rule_target;
  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 6 }}>
      <div style={box("var(--accent)")} title={lv.buy_comment || "지지선·하루 변동폭(ATR)으로 계산한 매입가"}>
        <p style={{ fontSize: 10, color: "var(--text-muted)", marginBottom: 2 }}>적정 매수가</p>
        <p style={{ fontWeight: 700, color: "var(--accent)", fontSize: 12.5 }}>{lv.buy_price ? fmtPrice(lv.buy_price, market) : "—"}</p>
        {lv.buy_low && lv.buy_high && (
          <p style={{ fontSize: 10, color: "var(--text-muted)" }}>{fmtPrice(lv.buy_low, market)}~{fmtPrice(lv.buy_high, market)}</p>
        )}
      </div>
      <div style={box("var(--green)")} title={target ? "AI 매매 규칙의 목표가 (산 값 + 목표 %)" : "장기 보유 — 목표가 없음"}>
        <p style={{ fontSize: 10, color: "var(--text-muted)", marginBottom: 2 }}>목표가</p>
        <p style={{ fontWeight: 700, color: "var(--green)", fontSize: 12.5 }}>{target ? fmtPrice(target, market) : "장기 보유"}</p>
      </div>
      <div style={box("var(--red)")} title={stop ? "AI 매매 규칙의 손절가 (산 값 − 손절 %)" : "장기 보유 — 순위가 밀리면 교체"}>
        <p style={{ fontSize: 10, color: "var(--text-muted)", marginBottom: 2 }}>손절가</p>
        <p style={{ fontWeight: 700, color: "var(--red)", fontSize: 12.5 }}>{stop ? fmtPrice(stop, market) : "순위로 교체"}</p>
      </div>
    </div>
  );
}

function Card({ it, market, intraday }: { it: any; market: string; intraday: boolean }) {
  return (
    <div className="card" data-testid="buy-card" style={{ display: "flex", flexDirection: "column", gap: 8, minWidth: 0 }}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 8, alignItems: "flex-start" }}>
        <div style={{ minWidth: 0 }}>
          <p style={{ fontWeight: 700, fontSize: 15, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{it.name}</p>
          <p style={{ fontSize: 11, color: "var(--text-muted)" }}>
            {it.symbol}{it.core ? " · 지수 ETF" : ""}{it.lrank ? ` · 장기 순위 ${it.lrank}위` : ""}{it.weight_pct ? ` · 비중 ${it.weight_pct}%` : ""}
          </p>
        </div>
        <WatchButton item={{ symbol: it.symbol, market, name: it.name }} />
      </div>
      <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
        <span style={{ fontWeight: 700, fontSize: 16 }}>{fmtPrice(it.price, market)}</span>
        {it.change_pct != null && <ChangeTag value={it.change_pct} />}
        <Status s={it.status} confirmed={it.confirmed} intraday={intraday} />
      </div>
      <p style={{ fontSize: 12, color: "var(--text-secondary)" }}>{it.status?.note}</p>
      <Levels it={it} market={market} />
      <p style={{ fontSize: 11.5, color: "var(--text-muted)", lineHeight: 1.5 }}>
        {it.score != null && <>AI 점수 {it.score} · 상승확률 {it.prob}%{it.grade ? ` · 퀀트 ${it.grade}` : ""}</>}
        {it.max_hold ? ` · 최대 ${it.max_hold}거래일 보유` : ""}
      </p>
      {it.reason && <p style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>{it.reason}</p>}
      {it.tags?.length > 0 && (
        <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
          {it.tags.map((t: string) => <span key={t} className="badge badge-neutral" style={{ fontSize: 10.5 }}>{t}</span>)}
        </div>
      )}
    </div>
  );
}

export default function BuyNow() {
  const [market, setMarket] = useState<"KR" | "US">(loadMarket);
  const qc = useQueryClient();
  const { data, isLoading, error, isFetching, dataUpdatedAt } = useQuery({
    queryKey: ["buy-now", market],
    queryFn: () => buyNowApi.get(market).then((r) => r.data),
    refetchInterval: (q) => ((q.state.data as any)?.running ? 5_000 : 60_000),
  });
  const refresh = useMutation({
    mutationFn: () => buyNowApi.refresh(market),
    onSuccess: () => setTimeout(() => qc.invalidateQueries({ queryKey: ["buy-now", market] }), 800),
  });
  const pick = (m: "KR" | "US") => {
    setMarket(m);
    try { localStorage.setItem("buy-market", m); } catch { /* 저장 못 해도 화면은 그대로 */ }
  };
  const r = data?.result;
  const intraday = r?.mode === "intraday";
  const rule = r?.short_rule;

  return (
    <div>
      <div style={{ marginBottom: 14 }}>
        <h1 style={{ fontSize: 20, fontWeight: 700, marginBottom: 4 }}>매수 추천</h1>
        <p style={{ color: "var(--text-muted)", fontSize: 13, lineHeight: 1.6 }}>
          AI 모의투자·KIS 모의투자 주문과 <strong>같은 AI 판단</strong>으로 지금 살 만한 종목과 적정 매수가를 보여 줘요.
          장중엔 {data?.interval_min ?? 10}분마다 지금 가격으로, 장이 끝나면 확정된 종가로 다시 판단해요.
        </p>
      </div>

      <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap", marginBottom: 10 }}>
        {(["KR", "US"] as const).map((m) => (
          <button key={m} className={`btn ${market === m ? "btn-primary" : "btn-ghost"}`} onClick={() => pick(m)} data-testid={`buy-market-${m}`}>
            {m === "KR" ? "🇰🇷 국내" : "🇺🇸 미국"}
          </button>
        ))}
        <span style={{ flex: 1 }} />
        <button className="btn btn-ghost" onClick={() => refresh.mutate()} disabled={!data?.can_refresh || refresh.isPending}
                title={data?.can_refresh ? "지금 다시 판단 (1~2분)" : "진행 중이거나 방금 판단함 (2분 간격)"} data-testid="buy-refresh">
          <RefreshCw size={14} className={data?.running ? "spin" : undefined} /> 지금 다시 판단
        </button>
      </div>

      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center", fontSize: 11.5, color: "var(--text-muted)", marginBottom: 12 }}
           data-testid="buy-base">
        {r && <span>{intraday ? `장중 판단 — ${hhmm(r.at)} 현재가 기준` : `종가 판단 — ${r.base_date} 종가 기준 (다음 장에 살 후보)`} · 후보 {r.universe}종목</span>}
        {data?.running && <span style={{ color: "var(--accent)" }}>AI 판단 중… (1~2분)</span>}
        {data?.next_at && !data.running && <span>다음 판단 {hhmm(data.next_at)}</span>}
        <FetchStatus updatedAt={dataUpdatedAt} fetching={isFetching} />
      </div>

      {isLoading && <p style={{ color: "var(--text-muted)" }}>불러오는 중...</p>}
      {error && <p style={{ color: "var(--red)" }}>{errMsg(error)}</p>}
      {data?.error && <p style={{ color: "var(--red)", fontSize: 13, marginBottom: 10 }} data-testid="buy-error">마지막 판단 실패 — {data.error}{r ? " (아래는 이전 결과)" : ""}</p>}
      {data && !r && !data.error && (
        <div className="card" style={{ marginBottom: 16 }}>
          <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>
            아직 판단 결과가 없어요 — 서버가 켜지고 3분 뒤 첫 판단을 시작해요 (1~2분). 바로 보려면 '지금 다시 판단'.
          </p>
        </div>
      )}

      {r && (
        <>
          {(r.regime || r.events?.length > 0) && (
            <p className="badge" style={{ display: "inline-block", marginBottom: 12, fontSize: 12, background: "color-mix(in srgb, var(--yellow) 12%, transparent)", color: "var(--text-secondary)" }}>
              시장 상태: {r.regime || "—"}{r.events?.length ? ` · 다음 거래일 이벤트: ${r.events.join(", ")}` : ""}
            </p>
          )}

          <section style={{ marginBottom: 22 }} data-testid="buy-picks">
            <h2 style={{ fontSize: 15, fontWeight: 700, marginBottom: 4 }}>
              AI 가 지금 사는 종목 <span style={{ fontSize: 11, color: "var(--green)", marginLeft: 4 }}>✓검증</span>
            </h2>
            <p style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 10, lineHeight: 1.6 }}>
              운용 방식 '<strong>{r.strategy?.label}</strong>' (과거 10·20년 검증으로 고른 기본값 — KIS 모의투자 자동 매매도 이 기준) 으로 빈 계좌가 지금 산다면.
              {market === "KR" ? " 장기 순위 종목은 손절·목표가 없이 보유하다 순위가 20위 밖으로 밀리면 교체해요." : " 미국은 종목 고르기가 지수를 이긴 적이 없어 지수 ETF 만 사요."}
            </p>
            {r.picks.length === 0
              ? <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>지금 사는 종목이 없어요.{r.notes?.length ? ` (${r.notes[0]})` : ""}</p>
              : <div className="card-grid">{r.picks.map((it: any) => <Card key={it.symbol} it={it} market={market} intraday={intraday} />)}</div>}
          </section>

          <section style={{ marginBottom: 18 }} data-testid="buy-short">
            <h2 style={{ fontSize: 15, fontWeight: 700, marginBottom: 4 }}>
              단기 AI 점수 상위 <span style={{ fontSize: 11, color: "var(--text-muted)", marginLeft: 4 }}>참고용</span>
            </h2>
            <p style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 10, lineHeight: 1.6 }}>
              AI 점수(상승확률 45 + 퀀트 35 + 매집 20) {rule?.buy_score}점↑ · 상승확률 {rule?.min_prob}%↑{rule?.trend_filter ? " · 50일선 위" : ""} 인 종목.
              손절 {rule?.stop_pct}% · 목표 {rule?.take_pct}% · 최대 {rule?.max_hold}거래일.{" "}
              <strong style={{ color: "var(--yellow)" }}>이 방식으로 사고판 과거 시뮬레이션은 지수 보유보다 못했어요</strong> (국내 20년 연 −3.3% vs KODEX 200 연 7.6%) — 확률이 높다는 보장이 아니에요.
            </p>
            {r.short.length === 0
              ? <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>지금 조건을 통과한 종목이 없어요.</p>
              : <div className="card-grid">{r.short.map((it: any) => <Card key={it.symbol} it={it} market={market} intraday={intraday} />)}</div>}
          </section>

          <p style={{ fontSize: 11.5, color: "var(--text-muted)", lineHeight: 1.7 }}>
            상태: <strong style={{ color: STATUS_COLOR.buy }}>지금 매수</strong> = 지금 가격이 적정가 범위 안 ·{" "}
            <strong style={{ color: STATUS_COLOR.limit }}>적정가 대기</strong> = 적정가에 지정가로 걸어 두기 ·{" "}
            <strong style={{ color: STATUS_COLOR.chase }}>쫓지 않음</strong> = 오늘 +3% 넘게 올라 비쌈 ·{" "}
            <strong style={{ color: STATUS_COLOR.falling }}>지켜보기</strong> = 오늘 −6% 넘게 급락 중.
            적정 매수가는 참고용 — 지수 ETF 검증에서 '전날 종가보다 낮게 지정가로 기다리기'는 바로 산 것보다 평균 0.1~0.4% 비쌌어요(안 체결되고 오른 날 때문).
            장중 판단은 종가로 검증된 AI 를 지금 가격에 적용한 근사예요. 투자 판단과 손실 책임은 본인에게 있어요.
          </p>
        </>
      )}
    </div>
  );
}
