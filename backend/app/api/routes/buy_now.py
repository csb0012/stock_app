"""매수 추천 화면 (/buy-now) — 장중 AI 판단(AI 모의투자·KIS 와 같은 함수)으로 지금 살 만한 종목 + 적정가. buy_now.py"""
from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.routes.auth import get_current_user
from app.core.bg import spawn
from app.models.user import User
from app.services import buy_now

router = APIRouter(prefix="/buy-now", tags=["buy-now"])


def _market(market: str) -> str:
    m = (market or "").upper()
    if m not in buy_now.MARKETS:
        raise HTTPException(status_code=422, detail="market 은 KR 또는 US")
    return m


@router.get("")
async def get_buy_now(market: str = Query("KR"), current_user: User = Depends(get_current_user)):
    """마지막 판단 결과 (없으면 result null + running/error) — 판단은 뒤에서 (장중 10분마다 · 장 마감 15분 뒤)"""
    return buy_now.view(_market(market))


@router.post("/refresh")
async def refresh_buy_now(market: str = Query("KR"), current_user: User = Depends(get_current_user)):
    """지금 다시 판단 (뒤에서 — 1~2분). 진행 중이거나 2분 안에 했으면 409"""
    m = _market(market)
    v = buy_now.view(m)
    if v["running"]:
        raise HTTPException(status_code=409, detail="판단이 이미 진행 중 — 끝나면 결과가 보입니다")
    if not v["can_refresh"]:
        raise HTTPException(status_code=409, detail=f"방금 판단했어요 — {buy_now.MANUAL_GAP_SEC // 60}분 뒤에 다시 누를 수 있어요")

    async def go():
        try:
            await buy_now.refresh(m, manual=True)
        except Exception as e:   # noqa: BLE001 — view 의 error 로 화면에 보임
            print(f"[buy_now] {m} 수동 판단 실패: {e}")
    spawn(go())
    return {"started": True}
