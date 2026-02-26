"""
KOSPI 종목 마스터(kospi_code.mst)를 읽어서 TB_STOCK에 저장합니다.

TB_STOCK 스키마(예시):
  - stock_code char(6) PK
  - stock_name varchar(50)
  - market varchar(50)  (여기서는 'KOSPI'로 저장)

사용 예:
  python -m app.import_kospi_mst_to_tb_stock --mst "/Users/suyoung/Downloads/kospi_code.mst"
"""

from __future__ import annotations

import argparse
import os
from typing import Iterable, Iterator, Tuple

from app.db import get_connection, ping_db


def iter_kospi_mst(mst_path: str) -> Iterator[Tuple[str, str]]:
    """
    kospi_code.mst 한 줄에서:
      - 단축코드: 앞 9칸(공백 포함) => strip() 후 보통 6자리 코드
      - 한글명: (표준코드 12칸까지 포함한 뒤) 21번째 이후 문자열

    원본 예시 로직:
      rf1 = row[0:len(row) - 228]
      rf1_1 = rf1[0:9].rstrip()
      rf1_3 = rf1[21:].strip()
    """
    if not os.path.exists(mst_path):
        raise FileNotFoundError(f"mst 파일이 없습니다: {mst_path}")

    # mst는 보통 cp949
    with open(mst_path, "r", encoding="cp949", errors="replace") as f:
        for line_no, row in enumerate(f, start=1):
            row = row.rstrip("\n")
            if not row:
                continue

            # 뒤쪽 228바이트(고정폭 part2) 제거
            if len(row) <= 228:
                continue
            rf1 = row[: len(row) - 228]

            short_code = rf1[0:9].strip()
            name = rf1[21:].strip()

            # 단축코드는 보통 6자리. 6자리 미만/초과면 가능한 범위에서 보정
            # (예: ETF/인덱스 등은 'F701...'처럼 보일 수 있어 스킵)
            if not short_code.isdigit():
                # 숫자 6자리만 DB에 넣을 거라면 여기서 제외
                continue

            if len(short_code) > 6:
                short_code = short_code[:6]
            elif len(short_code) < 6:
                short_code = short_code.zfill(6)

            if not name:
                name = f"종목_{short_code}"

            yield short_code, name


def upsert_tb_stock(rows: Iterable[Tuple[str, str]], market: str = "KOSPI", batch_size: int = 1000) -> int:
    """
    TB_STOCK에 (stock_code, stock_name, market) upsert.
    이미 있으면 stock_name/market 갱신.
    """
    conn = get_connection()
    inserted = 0
    try:
        with conn.cursor() as cur:
            sql = """
                INSERT INTO TB_STOCK (stock_code, stock_name, market)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    stock_name = VALUES(stock_name),
                    market = VALUES(market)
            """

            buf = []
            for stock_code, stock_name in rows:
                buf.append((stock_code, stock_name, market))
                if len(buf) >= batch_size:
                    cur.executemany(sql, buf)
                    inserted += len(buf)
                    print(f"✅ [TB_STOCK] upsert 진행중... 누적 {inserted}건")
                    buf.clear()

            if buf:
                cur.executemany(sql, buf)
                inserted += len(buf)
                print(f"✅ [TB_STOCK] upsert 진행중... 누적 {inserted}건")

        conn.commit()
        print(f"🎉 [TB_STOCK] upsert 완료: 총 {inserted}건")
        return inserted
    except Exception as e:
        conn.rollback()
        print(f"❌ [TB_STOCK] upsert 실패(rollback): {e}")
        raise
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mst", required=True, help="kospi_code.mst 파일 경로")
    parser.add_argument("--market", default="KOSPI", help="TB_STOCK.market에 저장할 값 (기본: KOSPI)")
    parser.add_argument("--batch", type=int, default=1000, help="배치 insert 크기 (기본: 1000)")
    args = parser.parse_args()

    print("🧪 [DB] ping 확인...")
    if not ping_db():
        raise SystemExit("DB 연결 실패(.env DB_* 확인)")

    rows = iter_kospi_mst(args.mst)
    upsert_tb_stock(rows, market=args.market, batch_size=args.batch)


if __name__ == "__main__":
    main()

