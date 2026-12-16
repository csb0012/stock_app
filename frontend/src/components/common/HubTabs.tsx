import { NavLink } from "react-router-dom";

/** 사이드바 메뉴 묶음 (2026-12-02 개편 — 메뉴 14개 → 5개, 2026-12-16 '매수 추천' 추가). 각 묶음 안의 화면은 위쪽 탭으로 오감.
 *  note = 이 화면이 AI 판단에 어떻게 쓰이는지·과거 검증 결과 (docs/ai-decision.md '신호별 쓸모 확인') */
export type HubTab = { to: string; label: string; tag?: "검증" | "참고용"; note: string };
export type Hub = { key: string; label: string; tabs: HubTab[] };

export const HUBS: Hub[] = [
  { key: "market", label: "대시보드", tabs: [
    { to: "/", label: "시장 요약", note: "지수·환율·빅테크·시장 상태 (주식 비중 판단에 쓰는 시장 상태 포함)" },
    { to: "/calendar", label: "경제 캘린더", note: "FOMC·주요 지표·옵션 만기·금통위 — 다음 날 이벤트면 AI 새 매수 금액을 절반으로" },
  ] },
  { key: "recs", label: "AI 추천", tabs: [
    { to: "/recommendations", label: "AI 추천", note: "" },
  ] },
  { key: "buy", label: "매수 추천", tabs: [
    { to: "/buy-now", label: "매수 추천", note: "" },
  ] },
  { key: "find", label: "종목 찾기", tabs: [
    { to: "/screener", label: "종목 검색", note: "이름·코드로 찾기 · 거래량·등락률 순위" },
    { to: "/quant", label: "퀀트 점수", tag: "검증", note: "AI 점수의 35% · 과거 검증: 상위 구간이 시장을 이긴 비율 78% vs 하위 36% (가장 강한 신호)" },
    { to: "/value", label: "가치주", tag: "검증", note: "저PER·저PBR·수익성 — 퀀트 점수의 '가치'·'수익성' 요인으로 판단에 들어감 (조건 목록은 후보 넓히기)" },
    { to: "/accumulation", label: "매집 탐지", tag: "참고용", note: "AI 점수의 20% (판단 성분은 효과 있음) · 화면의 '+20% 급등 예측'은 과거 검증 실패라 참고용" },
    { to: "/flows", label: "수급", tag: "참고용", note: "외국인·기관 동시 순매수 — 판단 후보 넓히기에만 · 검증 자료가 쌓이는 중" },
    { to: "/gurus", label: "투자 대가", tag: "참고용", note: "미국 — '따라 사기' 과거 검증을 통과할 때만 판단 후보에 넣음" },
    { to: "/themes", label: "테마", tag: "참고용", note: "판단에 안 씀 (검증 자료 없음) — 업종 흐름 보기용" },
  ] },
  { key: "mine", label: "내 종목", tabs: [
    { to: "/watchlist", label: "관심종목", note: "관심종목은 AI 모의투자·KIS 판단 후보에도 들어감" },
    { to: "/portfolio", label: "투자종목", note: "내가 산 종목 · 평가 손익" },
  ] },
  { key: "ai", label: "AI 모의투자·검증", tabs: [
    { to: "/paper", label: "AI 모의투자", note: "AI 판단(KIS 모의투자 주문과 같은 함수)으로 가상 계좌 운용 · 과거 시뮬레이션" },
    { to: "/predictions", label: "예측 검증", note: "AI 추천 확률이 실제로 맞았는지 · 학습 모델 채택 여부" },
  ] },
];

export function hubOf(path: string): Hub | undefined {
  return HUBS.find((h) => h.tabs.some((t) => t.to === path));
}

/** 묶음 안 화면이 2개 이상이면 본문 위에 탭 + 지금 화면 설명 한 줄 */
export default function HubTabs({ path }: { path: string }) {
  const hub = hubOf(path);
  if (!hub || hub.tabs.length < 2) return null;
  const cur = hub.tabs.find((t) => t.to === path);
  return (
    <div data-testid="hub-tabs" style={{ marginBottom: 18 }}>
      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
        {hub.tabs.map((t) => (
          <NavLink key={t.to} to={t.to} end className={({ isActive }) => `btn ${isActive ? "btn-primary" : "btn-ghost"}`}
            style={{ fontSize: 12.5, padding: "6px 12px", textDecoration: "none" }}>
            {t.label}
            {t.tag && <span style={{ fontSize: 10, marginLeft: 5, opacity: 0.8 }}>{t.tag === "검증" ? "✓검증" : "참고용"}</span>}
          </NavLink>
        ))}
      </div>
      {cur?.note && <p data-testid="hub-note" style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 8 }}>{cur.note}</p>}
    </div>
  );
}
