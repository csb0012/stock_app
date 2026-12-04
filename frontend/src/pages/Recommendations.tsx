import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { stockApi, watchlistApi, errMsg } from "../api/client";
import FetchStatus from "../components/common/FetchStatus";
import ChangeTag from "../components/common/ChangeTag";
import PredictionReasons from "../components/common/PredictionReasons";
import PriceLevels from "../components/common/PriceLevels";
import DaytimePrice, { extPrice, SessionTag } from "../components/common/DaytimePrice";
import QuantBadge, { TrackBadge } from "../components/common/QuantBadge";
import SignalBadges from "../components/common/SignalBadges";
import { RegimeWarning } from "../components/common/MarketRegime";
import NewsLink, { NewsSource } from "../components/common/NewsLink";
import { TrendingUp, Zap, AlertTriangle, RefreshCw, Newspaper, Star, Check } from "lucide-react";
import { sessionLabel, fmtPrice, fmtShares } from "../components/common/format";
import { LongTermDetail, BenchmarkCard, yrs } from "../components/common/LongTermPanel";
import SurgeRadar from "../components/common/SurgeRadar";

function Delta({ now, prev }: { now: number; prev?: number | null }) {
  if (prev === undefined || prev === null || prev === now) return null;
  const d = now - prev;
  return (
    <span style={{ fontSize: 11, fontWeight: 700, color: d > 0 ? "var(--green)" : "var(--red)", marginLeft: 6 }}>
      {d > 0 ? "▲" : "▼"}{Math.abs(d)}%p
    </span>
  );
}

function ProbabilityBar({ value, down = false }: { value: number; down?: boolean }) {
  // 하락 확률 막대: 높을수록 빨강 (상승 확률 막대와 색 의미를 맞춤)
  const color = down
    ? (value >= 65 ? "var(--red)" : value >= 45 ? "var(--yellow)" : "var(--green)")
    : (value >= 65 ? "var(--green)" : value >= 45 ? "var(--yellow)" : "var(--red)");
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
      <div style={{ flex: 1, height: 6, background: "var(--bg-secondary)", borderRadius: 3, overflow: "hidden" }}>
        <div style={{ width: `${value}%`, height: "100%", background: color, borderRadius: 3, transition: "width 0.6s" }} />
      </div>
      <span style={{ fontSize: 13, fontWeight: 700, color, minWidth: 36 }}>{value}%</span>
    </div>
  );
}

function WatchButton({ item, inList }: { item: any; inList: boolean }) {
  const qc = useQueryClient();
  const m = useMutation({
    mutationFn: () => watchlistApi.add(item.symbol, item.market, item.name),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["watchlist"] }),
  });
  const done = inList || m.isSuccess;
  return (
    <button
      title={m.error ? errMsg(m.error) : done ? "관심종목에 있음" : "관심종목 추가"}
      disabled={done || m.isPending}
      onClick={() => m.mutate()}
      data-testid="rec-watch"
      style={{ display: "flex", alignItems: "center", gap: 3, padding: "3px 8px", borderRadius: 6, border: "none", cursor: done ? "default" : "pointer",
        whiteSpace: "nowrap", flexShrink: 0,   // 좁은 카드에서 '관/심' 으로 세로로 쪼개지던 것
        background: m.error ? "color-mix(in srgb, var(--red) 10%, transparent)" : done ? "color-mix(in srgb, var(--green) 10%, transparent)" : "color-mix(in srgb, var(--accent) 10%, transparent)",
        color: m.error ? "var(--red)" : done ? "var(--green)" : "var(--accent)", fontSize: 11 }}
    >
      {done ? <Check size={12} /> : <Star size={12} />}
      {m.error ? "실패" : done ? "관심" : "관심+"}
    </button>
  );
}

function StockCard({ item, type, inWatchlist, downView = false, horizon, horizonLoading }: {
  item: any; type: "long" | "short"; inWatchlist: boolean; downView?: boolean; horizon?: any; horizonLoading?: boolean;
}) {
  const pred = item.prediction || {};
  const isKR = item.market === "KR";
  const isLong = type === "long";
  const ext = extPrice(item.daytime);   // 미국 프리·애프터마켓이면 현재가 자리에 그 가격

  return (
    <div className="card" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {/* Header */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
        <div style={{ minWidth: 0, flex: 1 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 2, flexWrap: "wrap" }}>
            <span style={{ fontWeight: 700, fontSize: 15 }}>{item.name || item.symbol}</span>
            <span className="badge badge-neutral">{item.symbol}</span>
            <span className="badge badge-neutral">{isKR ? "국내" : "미국"}</span>
          </div>
          <span style={{ color: "var(--text-muted)", fontSize: 12 }}>
            {ext && <><SessionTag d={ext} close={item.price} closeRate={item.change_rate} size={10.5} />{" "}</>}
            {fmtPrice(ext ? ext.price : item.price, item.market)}
            {isLong && item.per > 0 && <span> · PER {item.per.toFixed(1)} · PBR {item.pbr?.toFixed(1)}</span>}
          </span>
          {item.daytime && !ext && <div style={{ marginTop: 3 }}><DaytimePrice d={item.daytime} size={11.5} /></div>}
          {(item.quant || item.track) && (
            <div style={{ marginTop: 4, display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
              <QuantBadge q={item.quant} /><TrackBadge t={item.track} />
            </div>
          )}
          {item.signals && <div style={{ marginTop: 5 }}><SignalBadges s={item.signals} compact /></div>}
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 6, flexShrink: 0 }}>
          <WatchButton item={item} inList={inWatchlist} />
          {item.change_rate !== undefined && <ChangeTag value={ext ? ext.change_rate : item.change_rate} />}
        </div>
      </div>

      {/* 장기투자: 내일 확률 대신 과거 월봉 보유 기간 분석 */}
      {isLong && (
        <>
          {item.long_rank && (
            <div data-testid="long-rank" style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 12, flexWrap: "wrap" }}>
              <span className="badge" style={{ background: "color-mix(in srgb, var(--accent) 12%, transparent)", color: "var(--accent)", fontWeight: 700 }}>
                장기 순위 {item.long_rank.lrank}위 / {item.long_rank.ln.toLocaleString()}
              </span>
              <span style={{ color: "var(--text-muted)" }}>
                1년 모멘텀 {item.long_rank.lmom > 0 ? "+" : ""}{item.long_rank.lmom}% · 변동성 연 {item.long_rank.lvol}% · 52주 고점 대비 {item.long_rank.lhigh}%
              </span>
            </div>
          )}
          {horizon?.score != null && (
            <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 12 }}
              title={Object.entries(horizon.score_parts || {}).map(([k, v]) => `${k} ${v}`).join(" · ")}>
              <span style={{ fontWeight: 700, fontSize: 13 }}>과거 보유 통계 {horizon.score}/100</span>
              <span style={{ color: "var(--text-muted)" }}>
                {Object.entries(horizon.score_parts || {}).map(([k, v]) => `${k} ${v}`).join(" · ")}
              </span>
            </div>
          )}
          {horizon ? <LongTermDetail stats={horizon} price={item.price} market={item.market} />
            : <p style={{ fontSize: 12, color: "var(--text-muted)" }}>{horizonLoading ? "과거 월봉으로 장기 보유 분석 중…" : "장기 분석 데이터 없음"}</p>}
        </>
      )}

      {/* 다음 거래일 상승 확률 */}
      {!isLong && <>
      <div>
        {/* 하락확률 정렬이면 하락 확률을 크게, 아니면 상승 확률을 크게 (둘의 합은 항상 100) */}
        <p style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "var(--text-muted)", marginBottom: 6 }}>
          <span>
            {sessionLabel(pred)} {downView ? "하락" : "상승"} 확률
            <Delta now={downView ? 100 - pred.probability : pred.probability}
              prev={item.prev_probability == null ? item.prev_probability : downView ? 100 - item.prev_probability : item.prev_probability} />
          </span>
          <span>
            {downView ? "상승" : "하락"} 확률{" "}
            <strong style={{ color: downView ? "var(--green)" : "var(--red)" }}>
              {downView ? pred.probability || 50 : 100 - (pred.probability || 50)}%
            </strong>
          </span>
        </p>
        <ProbabilityBar value={downView ? 100 - (pred.probability || 50) : pred.probability || 50} down={downView} />
        {pred.signal && (
          <span style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 4, display: "block" }}>
            {pred.signal} · 신뢰도 {pred.confidence}
          </span>
        )}
      </div>

      {/* 변동성 이벤트 경고 (FOMC·CPI 발표, 옵션 만기일) — 확률에는 반영 안 함 */}
      {pred.events?.length > 0 && (
        <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
          {pred.events.map((e: string) => (
            <span key={e} className="badge" style={{ background: "color-mix(in srgb, var(--yellow) 14%, transparent)", color: "var(--yellow)", fontWeight: 600 }}>
              ⚠ {e}
            </span>
          ))}
        </div>
      )}

      {/* 국내 수급 (최근 5거래일 순매수) */}
      {item.flows && (
        <p style={{ fontSize: 11, color: "var(--text-muted)", display: "flex", gap: 10, flexWrap: "wrap" }}
          title={`${item.flows.from} ~ ${item.flows.to} 순매수 합계 (KIS)`}>
          <span>수급 {item.flows.days}일</span>
          {([["외국인", item.flows.frgn_qty], ["기관", item.flows.orgn_qty], ["개인", item.flows.prsn_qty]] as [string, number][]).map(([k, v]) => (
            <span key={k}>
              {k} <strong style={{ color: v > 0 ? "var(--green)" : v < 0 ? "var(--red)" : "var(--text-muted)" }}>{fmtShares(v)}</strong>
            </span>
          ))}
        </p>
      )}

      {/* 추천 매입가 / 목표가 / 손절가 */}
      {pred.target_price && (
        <>
        <PriceLevels pred={pred} market={item.market} />
        {(pred.buy_comment || pred.entry_comment) && (
          <p style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: -6 }}>
            💡 {pred.buy_comment || pred.entry_comment}
          </p>
        )}
        </>
      )}

      {/* 근거 */}
      <div style={{ borderTop: "1px solid var(--border)", paddingTop: 2 }}>
        <PredictionReasons pred={pred} />
      </div>
      </>}

      {/* 최근 뉴스 */}
      {item.news?.headlines?.length > 0 && (
        <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
          {item.news.headlines.slice(0, 2).map((h: any, i: number) => (
            <div key={i} style={{ display: "flex", gap: 6, fontSize: 11, color: "var(--text-muted)" }}>
              <Newspaper size={11} style={{ flexShrink: 0, marginTop: 2, color: h.tone === "pos" ? "var(--green)" : h.tone === "neg" ? "var(--red)" : "var(--text-muted)" }} />
              <NewsSource item={h} />
              <NewsLink item={h} style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }} />
            </div>
          ))}
        </div>
      )}

    </div>
  );
}

type Group = "KR" | "US" | "ETF";
type Sort = "default" | "prob_desc" | "down_desc" | "win5" | "p50_5" | "mdd";

const GROUPS: { key: Group; label: string; match: (x: any) => boolean }[] = [
  { key: "KR", label: "🇰🇷 국내 주식", match: (x) => x.market === "KR" && x.category === "stock" },
  { key: "US", label: "🇺🇸 미국", match: (x) => x.market === "US" && x.category !== "etf" },
  { key: "ETF", label: "ETF·ETN", match: (x) => x.category === "etf" },
];

const REFRESH_SEC = 15;

export default function Recommendations() {
  const [tab, setTab] = useState<"long" | "short">("long");  // 장기가 기본 (2026-12-02 — 과거 검증을 통과한 쪽)
  const [group, setGroup] = useState<Group>("KR");
  const [sort, setSort] = useState<Sort>("default");

  // 15초마다 현재가·뉴스로 상승 확률을 다시 계산한 결과를 받아옴
  const longQuery = useQuery({
    queryKey: ["longterm"],
    queryFn: () => stockApi.longterm().then((r) => r.data),
    enabled: tab === "long",
    // 서버가 이전 결과를 먼저 주고 뒤에서 재계산 중이면 3초 뒤 다시
    refetchInterval: (q) => (q.state.data?.refreshing ? 3000 : REFRESH_SEC * 1000),
    refetchIntervalInBackground: false,
  });

  const shortQuery = useQuery({
    queryKey: ["shortterm"],
    queryFn: () => stockApi.shortterm().then((r) => r.data),
    enabled: false,   // 단기 탭은 급등주 레이더로 바뀜 (2026-12-04) — 다음 날 확률 목록은 안 받음
    // 서버가 이전 결과를 먼저 주고 뒤에서 재계산 중이면 3초 뒤 다시
    refetchInterval: (q) => (q.state.data?.refreshing ? 3000 : REFRESH_SEC * 1000),
    refetchIntervalInBackground: false,
  });

  // 장기 보유 분석 (과거 월봉 통계) — 서버 6시간 캐시라 화면에서도 30분 동안은 다시 안 받음
  const horizonQuery = useQuery({
    queryKey: ["longterm-horizon"],
    queryFn: () => stockApi.longtermHorizon().then((r) => r.data),
    enabled: tab === "long",
    staleTime: 30 * 60 * 1000,
    refetchInterval: (q) => (q.state.data?.refreshing ? 5000 : false),
  });
  const hz = (x: any) => horizonQuery.data?.items?.[`${x.market}-${x.symbol}`];
  const h5 = (x: any) => hz(x)?.horizons?.["60"];

  const query = tab === "long" ? longQuery : shortQuery;
  const { data: watchlist = [] } = useQuery({ queryKey: ["watchlist"], queryFn: () => watchlistApi.list().then((r) => r.data) });
  const watchSet = new Set((watchlist as any[]).map((w) => `${w.market}-${w.symbol}`));
  const all: any[] = query.data?.items || [];
  const g = GROUPS.find((x) => x.key === group)!;
  const errors: any[] = (query.data?.errors || []).filter((e: any) => (group === "US" ? e.market === "US" : e.market === "KR"));

  // 15~85% 로 잘리기 전 값으로 정렬 (같은 85% 끼리도 순서가 정해지도록)
  const prob = (x: any) => x.prediction?.probability_exact ?? x.prediction?.probability ?? 0;
  const num = (v: any) => (typeof v === "number" ? v : -Infinity);
  const lrank = (x: any) => x.long_rank?.lrank ?? Infinity;   // 국내 장기 순위 (작을수록 위) — 없으면 맨 뒤
  const items = all
    .filter(g.match)
    .sort((a, b) =>
      tab === "long"
        ? sort === "win5" ? num(h5(b)?.win) - num(h5(a)?.win)
          : sort === "p50_5" ? num(h5(b)?.p50) - num(h5(a)?.p50)
          : sort === "mdd" ? num(hz(b)?.max_drawdown) - num(hz(a)?.max_drawdown)
          : group === "KR" ? (lrank(a) - lrank(b)) || (num(hz(b)?.score) - num(hz(a)?.score))
          : num(hz(b)?.score) - num(hz(a)?.score)
      : sort === "prob_desc" ? prob(b) - prob(a)
      : sort === "down_desc" ? prob(a) - prob(b)
      : prob(b) - prob(a)
    );

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h1 style={{ fontSize: 20, fontWeight: 700, marginBottom: 4 }}>AI 주식 추천</h1>
        <p style={{ color: "var(--text-muted)", fontSize: 13 }}>
          {tab === "long"
            ? "과거 월봉으로 1·3·5·10년 보유 시 이익 확률·수익률 범위와 보유 기간 분석"
            : `학습 모델·기술적 분석 + 뉴스 분위기 · ${REFRESH_SEC}초마다 현재가·뉴스로 확률 재계산`} · 투자 손실에 대한 책임은 본인에게 있습니다
        </p>
      </div>

      {/* Disclaimer */}
      {tab === "long" ? (
        <div className="card" style={{ display: "flex", gap: 10, alignItems: "flex-start", marginBottom: 20, borderColor: "color-mix(in srgb, var(--yellow) 30%, transparent)", background: "color-mix(in srgb, var(--yellow) 4%, transparent)" }}>
          <AlertTriangle size={15} style={{ color: "var(--yellow)", flexShrink: 0, marginTop: 1 }} />
          <p style={{ fontSize: 12, color: "var(--text-secondary)", lineHeight: 1.6 }}>
            {horizonQuery.data?.disclaimer || "과거 월봉으로 '그때 사서 N년 보유했다면'을 모든 달에 대해 계산한 통계입니다. 미래를 보장하지 않습니다."}
            {" "}예상 가격 = 지금 가격 × (1 + 과거 수익률). 과거 보유 통계 점수 = 5년 이익 확률 40 + 지수 대비 30 + 최대 낙폭 20 + 데이터 길이 10
            (지난 성적 요약일 뿐 — 20년 검증에서 앞으로 오를 종목을 고르는 힘은 없었음).
            {" "}<strong>국내 장기 순위</strong> = 1년 모멘텀·안정성·52주 고점 근접 (국내 전 종목 중 순위, 장기 AI 와 같음 — 20년 검증 통과, 상위 10종목을 이 목록에 더함).
            미국은 검증을 통과한 순위가 없어 과거 통계 순서로만 보여줍니다.
          </p>
        </div>
      ) : (
      <div className="card" style={{ display: "flex", gap: 10, alignItems: "flex-start", marginBottom: 20, borderColor: "color-mix(in srgb, var(--yellow) 30%, transparent)", background: "color-mix(in srgb, var(--yellow) 4%, transparent)" }}>
        <AlertTriangle size={15} style={{ color: "var(--yellow)", flexShrink: 0, marginTop: 1 }} />
        <p style={{ fontSize: 12, color: "var(--text-secondary)", lineHeight: 1.6 }}>
          상승 확률은 과거 2년 일봉으로 학습한 모델(백테스트에서 기존 지표 점수보다 잘 맞을 때만 사용, 아니면 RSI·MACD·볼린저·이평 점수)에
          뉴스·외부 데이터를 소폭 반영한 값이며, 미래 수익을 보장하지 않습니다.
          실제 적중률은 사이드바의 "예측 검증"에서 확인할 수 있습니다.
        </p>
      </div>
      )}

      {/* 장기/단기 탭 — 장기(검증 통과) 먼저 */}
      <div style={{ display: "flex", gap: 8, marginBottom: 6, flexWrap: "wrap" }}>
        <button className={`btn ${tab === "long" ? "btn-primary" : "btn-ghost"}`} onClick={() => { setTab("long"); setSort("default"); }}>
          <TrendingUp size={14} />
          장기투자 추천 <span style={{ fontSize: 10, opacity: 0.8 }}>✓검증</span>
        </button>
        <button className={`btn ${tab === "short" ? "btn-primary" : "btn-ghost"}`} onClick={() => { setTab("short"); setSort("default"); }}>
          <Zap size={14} />
          급등주 레이더 <span style={{ fontSize: 10, opacity: 0.8 }}>참고용</span>
        </button>
      </div>
      <p data-testid="recs-basis" style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 12 }}>
        {tab === "long"
          ? "기준: 국내 = 장기 순위(1년 모멘텀·안정성·52주 고점 근접) — 20년 검증 통과, AI 모의투자·KIS 국내 '반반(장기)' 와 같은 기준. 미국은 검증을 통과한 순위가 없어 과거 보유 통계만."
          : "오늘 강한 종목·주도 테마·신고가 돌파를 보여주고, 신호마다 과거 성과를 같이 표시 — 국장·미장 검증에서 따라 사서 시장을 꾸준히 이긴 급등 신호는 없었음 (AI 매매에는 안 씀)."}
      </p>

      {tab === "short" ? (
        <>
          <div style={{ display: "flex", gap: 6, marginBottom: 12 }}>
            {(["KR", "US"] as const).map((m) => (
              <button key={m} className={`btn ${(group === "US" ? "US" : "KR") === m ? "btn-primary" : "btn-ghost"}`} style={{ minWidth: 80 }} onClick={() => setGroup(m)}>
                {m === "KR" ? "🇰🇷 국내" : "🇺🇸 미국"}
              </button>
            ))}
          </div>
          <SurgeRadar market={group === "US" ? "US" : "KR"} />
        </>
      ) : (<>
      {/* 분류 + 정렬 */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, marginBottom: 12, flexWrap: "wrap" }}>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          {GROUPS.map((x) => (
            <button key={x.key} className={`btn ${group === x.key ? "btn-primary" : "btn-ghost"}`} style={{ minWidth: 80 }} onClick={() => setGroup(x.key)}>
              {x.label} ({all.filter(x.match).length})
            </button>
          ))}
        </div>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          {((tab === "long" ? [
            ["default", group === "KR" ? "장기 순위순" : "과거 통계 점수순"],
            ["win5", "5년 이익 확률순"],
            ["p50_5", "5년 보통 수익률순"],
            ["mdd", "낙폭 작은 순"],
          ] : [
            ["default", "추천순"],
            ["prob_desc", "상승확률 높은 순"],
            ["down_desc", "하락확률 높은 순"],
          ]) as [Sort, string][]).map(([k, label]) => (
            <button key={k} className={`btn ${sort === k ? "btn-primary" : "btn-ghost"}`} style={{ fontSize: 12, padding: "6px 10px" }} onClick={() => setSort(k)}>
              {label}
            </button>
          ))}
        </div>
      </div>

      <RegimeWarning market={group === "KR" ? "KR" : "US"} />

      {query.data?.updated_at && (
        <p style={{ display: "flex", alignItems: "center", gap: 6, color: "var(--text-muted)", fontSize: 12, marginBottom: 14, flexWrap: "wrap" }}>
          <FetchStatus updatedAt={query.data.updated_at} fetching={query.isFetching || query.data.refreshing}
                       error={query.data.refresh_error || (query.error ? errMsg(query.error) : null)} />
          <span>· {REFRESH_SEC}초마다 자동 갱신</span>
          {query.data.live_errors?.length > 0 && (
            <span style={{ color: "var(--yellow)" }}> · 현재가 조회 실패: {query.data.live_errors.join(" / ")}</span>
          )}
        </p>
      )}

      {/* 장기: 비교 지수 + 분석 상태 */}
      {tab === "long" && (
        <div style={{ marginBottom: 16, display: "flex", flexDirection: "column", gap: 8 }}>
          {horizonQuery.data && (
            <p style={{ display: "flex", gap: 6, color: "var(--text-muted)", fontSize: 12, flexWrap: "wrap" }}>
              <span>장기 분석</span>
              <FetchStatus updatedAt={horizonQuery.data.updated_at} fetching={horizonQuery.isFetching || horizonQuery.data.refreshing}
                           error={horizonQuery.data.refresh_error} />
            </p>
          )}
          {horizonQuery.isLoading && <p style={{ color: "var(--text-muted)", fontSize: 12 }}>과거 월봉으로 장기 보유 분석 중… (처음엔 KIS·Yahoo 에서 수십 년치를 받느라 30초~1분)</p>}
          {horizonQuery.error && (
            <p style={{ color: "var(--red)", fontSize: 12 }}>장기 분석 실패 — {errMsg(horizonQuery.error)}</p>
          )}
          {horizonQuery.data && (
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(320px, 1fr))", gap: 8 }}>
              {(group === "KR" ? ["KR"] : ["NAS", "US"]).map((k) => <BenchmarkCard key={k} b={horizonQuery.data.benchmarks?.[k]} />)}
            </div>
          )}
          {(horizonQuery.data?.errors || []).filter((e: any) => (group === "KR" ? e.market === "KR" : e.market === "US")).length > 0 && (
            <p style={{ color: "var(--yellow)", fontSize: 12 }}>
              장기 분석 못한 종목: {(horizonQuery.data.errors as any[]).filter((e) => (group === "KR" ? e.market === "KR" : e.market === "US"))
                .slice(0, 3).map((e) => `${e.symbol}: ${e.error}`).join(" / ")}
            </p>
          )}
        </div>
      )}

      {query.isLoading && (
        <div style={{ color: "var(--text-muted)", textAlign: "center", paddingTop: 60 }}>분석 중... (처음엔 KIS·뉴스를 받느라 10~20초 걸립니다)</div>
      )}
      {query.error && (
        <div className="card" style={{ padding: 20, borderColor: "color-mix(in srgb, var(--red) 40%, transparent)", marginBottom: 16 }}>
          <p style={{ color: "var(--red)", fontWeight: 600, marginBottom: 6 }}>추천 분석 실패{query.data ? " — 아래는 이전 결과" : ""}</p>
          <p style={{ color: "var(--text-secondary)", fontSize: 13 }}>{errMsg(query.error)}</p>
        </div>
      )}
      {errors.length > 0 && (
        <p style={{ color: "var(--yellow)", fontSize: 12, marginBottom: 12 }}>
          분석 못한 종목 {errors.length}개: {errors.slice(0, 3).map((e) => `${e.symbol}: ${e.error}`).join(" / ")}{errors.length > 3 ? " …" : ""}
        </p>
      )}
      {query.data && items.length === 0 && (
        <p style={{ color: "var(--text-muted)", textAlign: "center", paddingTop: 40 }}>
          {group === "ETF" ? "오늘 거래량 급증 종목 중 해당 분류가 없습니다 (단기/스윙 탭에서 주로 나옵니다)" : "추천 종목이 없습니다"}
        </p>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(380px, 1fr))", gap: 16 }}>
        {items.map((item: any) => (
          <StockCard key={`${item.market}-${item.symbol}`} item={item} type={tab} inWatchlist={watchSet.has(`${item.market}-${item.symbol}`)} downView={sort === "down_desc"}
            horizon={tab === "long" ? hz(item) : undefined} horizonLoading={horizonQuery.isLoading} />
        ))}
      </div>
      </>)}
    </div>
  );
}
