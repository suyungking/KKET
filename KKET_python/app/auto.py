"""
auto.py
단일 실행으로:
1) KOSPI 종목 마스터(kospi_code.mst) -> TB_STOCK 적재
2) DART corp_code 매핑 업데이트 (공시용 종목-기업 매핑)
3) DART 재무요약 자동 수집 (TB_DART_SUMMARY, 공시 데이터)
4) 일별 수급 데이터 자동 수집 (TB_TRADE_DAILY)
"""

import os
import argparse

from app.db import ping_db
from app.stock import iter_kospi_mst, upsert_tb_stock
from app.dart import (
    download_and_parse_corpcode,
    update_tb_stock_corp_code,
    update_dart_summary_auto,
)
from app.daily import batch_fetch_trades


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mst",
        default=os.getenv("KOSPI_MST_PATH", "/Users/suyoung/KKET/KKET_python/store/kospi_code.mst"),
        help="kospi_code.mst 파일 경로 (기본: /Users/suyoung/KKET/KKET_python/store/kospi_code.mst 또는 KOSPI_MST_PATH)",
    )
    parser.add_argument(
        "--market",
        default="KOSPI",
        help="TB_STOCK.market 값 (기본: KOSPI)",
    )
    parser.add_argument(
        "--batch",
        type=int,
        default=1000,
        help="TB_STOCK 배치 insert 크기 (기본: 1000)",
    )
    args = parser.parse_args()

    print("🧪 [DB] ping 확인...")
    if not ping_db():
        raise SystemExit("DB 연결 실패(.env DB_* 확인)")

    # 1) KOSPI 종목 마스터 -> TB_STOCK (종목 목록 먼저 필요)
    print("📥 [TB_STOCK] KOSPI mst 적재 시작")
    print(f"📄 mst 경로: {args.mst}")
    if not os.path.exists(args.mst):
        raise SystemExit(f"❌ mst 파일이 없습니다: {args.mst}")
    rows = iter_kospi_mst(args.mst)
    inserted = upsert_tb_stock(rows, market=args.market, batch_size=args.batch)
    print(f"✅ [TB_STOCK] 적재 완료: {inserted}건")

    # 2) DART corp_code 매핑 업데이트 (공시 데이터용 종목↔기업 매핑)
    print("📥 [DART] corp_code 매핑 업데이트 시작")
    mapping = download_and_parse_corpcode()
    print(f"상장사(stock_code 있는 기업) 매핑 수: {len(mapping)}")
    update_tb_stock_corp_code(mapping)

    # 3) DART 재무요약 자동 수집 (공시 재무 + 발행주식수)
    print("📥 [DART] 재무요약 자동 수집 시작")
    update_dart_summary_auto(
        reprt_codes=["11013", "11012", "11014", "11011"],
        fs_div="CFS",
        limit=None,
    )

    # 4) 일별 수급 데이터 자동 수집 (TB_TRADE_DAILY)
    print("📥 [DAILY] 수급 데이터 자동 수집 시작")
    batch_fetch_trades()


if __name__ == "__main__":
    main()
