import datetime

from typing import Optional

from app.db import get_connection
from app.daily import fetch_investor_trade_by_stock_daily, find_first_list_in_json


def get_stock_code_by_corp_code(corp_code: str) -> Optional[str]:
    """TB_STOCK에서 corp_code로 stock_code 한 개를 찾는다."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT stock_code FROM TB_STOCK WHERE corp_code=%s ORDER BY stock_code LIMIT 1",
                (corp_code,),
            )
            row = cur.fetchone()
            return row[0] if row else None
    finally:
        conn.close()


def print_raw_from_api_for_yesterday(corp_code: str) -> None:
    """
    특정 corp_code 에 대해,
    오늘 기준 days일 전부터 오늘까지 KIS API를 직접 호출해서
    우리가 '아무 처리도 하기 전' 원본 row를 그대로 출력한다.
    """
    stock_code = get_stock_code_by_corp_code(corp_code)
    if not stock_code:
        print(f"TB_STOCK에서 corp_code={corp_code} 에 해당하는 stock_code를 찾지 못했습니다.")
        return

    today = datetime.date.today()
    target_date = today - datetime.timedelta(days=1)
    yyyymmdd = target_date.strftime("%Y%m%d")

    print(f"corp_code={corp_code}, stock_code={stock_code}, 대상일={target_date} (어제 1일치, 원본 출력)")

    print("\n" + "=" * 80)
    print(f"[{yyyymmdd}] KIS API 원본 rows")

    resp = fetch_investor_trade_by_stock_daily(
        stock_code=stock_code,
        date_yyyymmdd=yyyymmdd,
    )
    rows = find_first_list_in_json(resp) or []

    if not rows:
        print("  (rows 없음)")
        return

    # 원본 row 중에서 우리가 관심 있는 필드만 출력
    interested_keys = [
        "stck_bsop_date",
        "frgn_ntby_qty",
        "orgn_ntby_qty",
        "prsn_ntby_qty",
        "scrt_ntby_qty",
        "ivtr_ntby_qty",
        "insu_ntby_qty",
        "bank_ntby_qty",
        "mrbn_ntby_qty",
        "fund_ntby_qty",
        "pe_fund_ntby_vol",
        "etc_corp_ntby_vol",
    ]

    for idx, row in enumerate(rows, start=1):
        print(f"\n  --- row #{idx} (필드 발췌) ---")
        for k in interested_keys:
            if k in row:
                print(f"  {k}: {row.get(k)}")

    # 테스트용: 우리가 원하는 명칭으로 직접 가공해서 한번 더 출력
    print("\n[가공 결과 - 우리 명칭 기준 (테스트 전용 매핑)]")
    r0 = rows[0]

    def to_int(val):
        if val is None or val == "":
            return 0
        try:
            return int(str(val).replace(",", ""))
        except Exception:
            return 0

    # KIS 명세 기준 순매수 "수량" 필드 매핑 (테스트 전용)
    mapped = {
        "외국인": to_int(r0.get("frgn_ntby_qty")),
        "기관계": to_int(r0.get("orgn_ntby_qty")),
        "개인": to_int(r0.get("prsn_ntby_qty")),
        "금융투자": to_int(r0.get("scrt_ntby_qty")),
        "투신": to_int(r0.get("ivtr_ntby_qty")),
        "보험": to_int(r0.get("insu_ntby_qty")),
        "은행": to_int(r0.get("bank_ntby_qty")),
        "기타금융": to_int(r0.get("mrbn_ntby_qty")),
        "연기금등": to_int(r0.get("fund_ntby_qty")),
        # 요청하신 매핑: vol 기준 ntby 필드 사용
        "사모펀드": to_int(r0.get("pe_fund_ntby_vol")),
        "기타법인": to_int(r0.get("etc_corp_ntby_vol")),
    }

    order = [
        "외국인",
        "기관계",
        "개인",
        "금융투자",
        "투신",
        "보험",
        "은행",
        "기타금융",
        "연기금등",
        "사모펀드",
        "기타법인",
    ]

    for name in order:
        print(f"  {name:6s}: {mapped.get(name, 0):>12,}")


if __name__ == "__main__":
    # 예시: 유한양행 (corp_code=00145109) ─ 어제 1일치, KIS 원본 그대로 출력
    print_raw_from_api_for_yesterday("00145109")

