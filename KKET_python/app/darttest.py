from datetime import datetime
import sys
from typing import Optional

from app.dart import (
    fetch_fnltt_singl_acnt,
    fetch_fnltt_singl_acnt_all,
    fetch_stock_totqy_status,
    fetch_summary_with_fs_fallback,
    normalize_account_name,
)

def _is_income_related_row(row: dict) -> bool:
    """손익계산서/포괄손익 쪽이거나, 매출·영업 관련 계정명이면 True (빠르게 훑기용)"""
    sj = str(row.get("sj_nm") or "")
    nm = str(row.get("account_nm") or "")
    if any(x in sj for x in ("손익", "포괄손익", "포괄손익계산서", "손익계산서")):
        return True
    keys = ("매출", "영업수익", "수익", "이자수익", "수수료")
    return any(k in nm for k in keys)


def dump_fnltt_accounts(
    corp_code: str,
    bsns_year: str,
    reprt_code: str,
    *,
    income_only: bool = False,
) -> None:
    """
    fnlttSinglAcnt.json 원본 list를 사람이 읽기 좋게 출력.
    - income_only=True: sj_nm이 손익/포괄손익 이거나, 계정명에 매출/영업 등이 든 행만
    - income_only=False: 전체 행
    """
    data = fetch_fnltt_singl_acnt(corp_code, bsns_year, reprt_code)
    status = data.get("status")
    msg = data.get("message")
    print(f"  status={status!r} message={msg!r}")
    if status != "000":
        return

    rows = data.get("list") or []
    if income_only:
        rows = [r for r in rows if _is_income_related_row(r)]
        print(f"  (income_only 필터 적용 후 {len(rows)}행)")
    else:
        print(f"  (전체 {len(rows)}행)")

    # 헤더: DART가 주는 키는 종목마다 조금 다를 수 있음
    for i, r in enumerate(rows, 1):
        fs = r.get("fs_div")
        sj = (r.get("sj_nm") or "").strip()
        nm = (r.get("account_nm") or "").strip()
        aid = (r.get("account_id") or "").strip()
        th = r.get("thstrm_amount")
        ad = r.get("thstrm_add_amount")
        print(f"    {i:3} [{fs}] {sj[:24]:<24} | {nm}")
        if aid:
            print(f"         account_id={aid}  thstrm={th!s}  thstrm_add={ad!s}")


def dump_corps_2023(
    corp_codes: list[str],
    reprt_codes: Optional[list[str]] = None,
) -> None:
    """지정 corp_code들에 대해 2023 사업연도 데이터만 덤프."""
    year = "2023"
    reprt_codes = reprt_codes or ["11011"]  # 사업보고서(연간) — 23년 실적은 보통 11011

    for corp_code in corp_codes:
        print("\n" + "#" * 80)
        print(f"corp_code={corp_code}  bsns_year={year}")
        for rc in reprt_codes:
            print("\n" + "-" * 70)
            print(f"reprt_code={rc}  (11011=사업, 11012=반기, 11014=3분기, 11013=1분기)")
            print("[전체 행]")
            dump_fnltt_accounts(corp_code, year, rc, income_only=False)
            print("[손익/매출 키워드 위주 필터]")
            dump_fnltt_accounts(corp_code, year, rc, income_only=True)


def dump_year_all_reprts(
    corp_code: str,
    bsns_year: str,
    *,
    reprt_codes: Optional[list[str]] = None,
    with_summary: bool = True,
) -> None:
    """
    한 사업연도(bsns_year)에 대해 공시 유형별로 fnlttSinglAcnt 원문 + (선택) 요약 추출까지 출력.
    - DART는 (corp_code, bsns_year, reprt_code) 조합마다 응답이 달라짐 — 2023이 '안 나오는' 경우
      보통 11011만 보면 해당 연도 사업보고 미제출/코드 불일치로 빈 응답일 수 있음.
    """
    codes = reprt_codes or ["11011", "11012", "11014", "11013"]
    print("\n" + "#" * 80)
    print(f"dump_year_all_reprts corp_code={corp_code} bsns_year={bsns_year}")
    print(f"reprt_codes={codes} (11011=사업 11012=반기 11014=3분기 11013=1분기)")

    for rc in codes:
        print("\n" + "-" * 70)
        print(f"reprt_code={rc}")
        print("[전체 행 — fnlttSinglAcnt]")
        dump_fnltt_accounts(corp_code, bsns_year, rc, income_only=False)
        print("[손익/매출 키워드 위주 필터]")
        dump_fnltt_accounts(corp_code, bsns_year, rc, income_only=True)

        if with_summary:
            print("\n[요약 — fetch_summary_with_fs_fallback CFS→OFS, debug]")
            summary = fetch_summary_with_fs_fallback(
                corp_code=corp_code,
                bsns_year=str(bsns_year),
                reprt_code=rc,
                preferred_fs_div="CFS",
                debug=True,
            )
            if not summary:
                print("  (summary 없음)")
            else:
                print(f"  fs_div: {summary.get('fs_div')}")
                print(f"  revenue: {summary.get('revenue')}  revenue_reason: {summary.get('revenue_reason')}")
                print(f"  operating_income: {summary.get('operating_income')}")
                print(
                    f"  net_income_parent: {summary.get('net_income_parent')} "
                    f"({summary.get('net_income_parent_reason')})"
                )
                print(f"  net_income_total: {summary.get('net_income_total')}")
                print(
                    f"  total_assets / liabilities / equity: "
                    f"{summary.get('total_assets')} / {summary.get('total_liabilities')} / {summary.get('total_equity')}"
                )


def _row_matches_keywords(row: dict, keywords: list[str]) -> bool:
    """keywords 중 하나라도 account_nm(원문 또는 normalize_account_name)에 포함되면 True."""
    nm_raw = str(row.get("account_nm") or "")
    nm_norm = normalize_account_name(nm_raw)
    for kw in keywords:
        if not kw:
            continue
        if kw in nm_raw or kw in nm_norm:
            return True
    return False


def dump_account_nm_matches(
    corp_code: str,
    bsns_year: str,
    reprt_code: str,
    keywords: list[str],
    *,
    use_all_api: bool = True,
    income_stmt_only: bool = False,
) -> None:
    """
    주요계정(fnlttSinglAcnt) 및 선택적으로 전체계정(fnlttSinglAcntAll CFS/OFS)에서
    account_nm에 키워드가 걸리는 행만 출력 (net_income_parent 디버깅용).

    - income_stmt_only=True이면 sj_div/sj_nm이 손익·포괄손익 문맥인 행만
      (dart.py pick_net_income_parent와 비슷한 필터)
    """
    if not keywords:
        print("(키워드 없음)")
        return

    def _income_stmt_row(r: dict) -> bool:
        sj_div = str(r.get("sj_div") or "").strip().upper()
        sj_nm = normalize_account_name(r.get("sj_nm"))
        return (
            sj_div in ("IS", "CIS")
            or ("손익계산서" in sj_nm)
            or ("포괄손익계산서" in sj_nm)
        )

    def _print_block(title: str, rows: list[dict]) -> None:
        picked = []
        for r in rows:
            if income_stmt_only and not _income_stmt_row(r):
                continue
            if _row_matches_keywords(r, keywords):
                picked.append(r)
        print(f"  [{title}] 매칭 {len(picked)}행 (keywords={keywords!r})")
        if not picked:
            return
        try:
            picked.sort(key=lambda r: int(r.get("ord") or 0))
        except Exception:
            pass
        for r in picked:
            fs = r.get("fs_div")
            ord_v = r.get("ord")
            sj_d = (r.get("sj_div") or "").strip()
            sj_n = (r.get("sj_nm") or "").strip()
            nm = (r.get("account_nm") or "").strip()
            nm_norm = normalize_account_name(nm)
            th = r.get("thstrm_amount")
            ad = r.get("thstrm_add_amount")
            print(
                f"    ord={ord_v} fs={fs} sj_div={sj_d!r} | sj_nm={sj_n[:40]!r}"
            )
            print(f"      account_nm={nm!r}")
            print(f"      normalized = {nm_norm!r}")
            print(f"      thstrm_amount={th!s} thstrm_add_amount={ad!s}")

    print("\n" + "=" * 80)
    print(
        f"account_nm 검색 corp_code={corp_code} bsns_year={bsns_year} "
        f"reprt_code={reprt_code} income_stmt_only={income_stmt_only}"
    )

    data = fetch_fnltt_singl_acnt(corp_code, bsns_year, reprt_code)
    st = data.get("status")
    print(f"  fnlttSinglAcnt status={st!r} message={data.get('message')!r}")
    if st == "000":
        _print_block("fnlttSinglAcnt", data.get("list") or [])

    if not use_all_api:
        return

    for fd in ("CFS", "OFS"):
        data_all = fetch_fnltt_singl_acnt_all(
            corp_code, bsns_year, reprt_code, fs_div=fd
        )
        sta = data_all.get("status")
        n = len(data_all.get("list") or [])
        print(f"  fnlttSinglAcntAll fs_div={fd} status={sta!r} list={n}")
        if sta == "000":
            _print_block(f"fnlttSinglAcntAll:{fd}", data_all.get("list") or [])


def dump_revenue_accounts_all(
    corp_code: str,
    bsns_year: str,
    reprt_codes: list[str],
) -> None:
    """
    fnlttSinglAcntAll에서 매출/영업수익 계정 후보만 출력.
    - 손익/포괄손익 계정(sj_nm)으로 제한
    """
    keys = ("매출", "영업수익", "수익", "용역료", "수수료")
    for rc in reprt_codes:
        print("\n" + "=" * 70)
        print(f"[revenue-only] corp_code={corp_code} year={bsns_year} reprt_code={rc}")
        for fs in ("CFS", "OFS"):
            data = fetch_fnltt_singl_acnt_all(corp_code, bsns_year, rc, fs_div=fs)
            status = data.get("status")
            msg = data.get("message")
            rows = data.get("list") or []
            print(f"  fs={fs} status={status!r} message={msg!r} total={len(rows)}")
            if status != "000":
                continue

            picked = []
            for r in rows:
                sj = str(r.get("sj_nm") or "")
                nm = str(r.get("account_nm") or "")
                if ("손익" in sj or "포괄손익" in sj) and any(k in nm for k in keys):
                    picked.append(r)

            if not picked:
                print("    - (매출/수익 후보 없음)")
                continue

            for i, r in enumerate(picked, 1):
                sj = (r.get("sj_nm") or "").strip()
                nm = (r.get("account_nm") or "").strip()
                th = r.get("thstrm_amount")
                ad = r.get("thstrm_add_amount")
                print(f"    {i:2}. {sj} | {nm} | th={th!s} add={ad!s}")


def test_corp_code(
    corp_code: str,
    base_year: Optional[int] = None,
    *,
    years: Optional[list[int]] = None,
) -> None:
    """
    DB 저장 없이 DART 응답을 콘솔로 확인하는 테스트.
    - 재무요약: CFS -> OFS fallback 포함
    - 주식총수(istc_totqy): 연도/보고서 fallback 포함 + 어떤 조합으로 잡혔는지(meta) 출력
    """
    reprt_codes = ["11011", "11012", "11014", "11013"]

    if years is not None:
        year_list = list(years)
    else:
        year = base_year or datetime.now().year
        year_list = [year - 2, year - 1, year]
    print(f"corp_code={corp_code}, years={year_list}")

    for y in year_list:
        for reprt_code in reprt_codes:
            print("\n" + "=" * 70)
            print(f"[재무요약] year={y}, reprt_code={reprt_code} (CFS->OFS)")
            summary = fetch_summary_with_fs_fallback(
                corp_code=corp_code,
                bsns_year=str(y),
                reprt_code=reprt_code,
                preferred_fs_div="CFS",
                debug=True,
            )
            if not summary:
                print("  - summary: (없음)")
            else:
                print(f"  - fs_div: {summary.get('fs_div')}")
                print(f"  - total_assets: {summary.get('total_assets')}")
                print(f"  - total_liabilities: {summary.get('total_liabilities')}")
                print(f"  - total_equity: {summary.get('total_equity')}")
                print(f"  - revenue: {summary.get('revenue')}")
                print(f"  - operating_income: {summary.get('operating_income')}")
                print(
                    f"  - net_income_parent: {summary.get('net_income_parent')} / net_income_total: {summary.get('net_income_total')}"
                )

            print("\n[주식총수] year/report fallback 포함")
            istc_totqy, meta = fetch_stock_totqy_status(
                corp_code,
                str(y),
                reprt_code,
                max_year_back=3,
                debug=True,
                return_meta=True,
            )
            print(f"  - istc_totqy: {istc_totqy}")
            print(f"  - meta: {meta}")


if __name__ == "__main__":
    # 사용법:
    #   cd KKET_python && python -m app.darttest
    #   cd KKET_python && python -m app.darttest 00120182 2023
    #       → 해당 사업연도 11011·11012·11014·11013 전부 원문 + 요약
    #   cd KKET_python && python -m app.darttest test 00120182 2023
    #       → 위 연도만 반복 요약·주식수 (test_corp_code)
    #   cd KKET_python && python -m app.darttest 00119195 2023 11013 귀속 지배 소유주 순이익
    if len(sys.argv) == 3:
        _corp, _y = sys.argv[1], sys.argv[2]
        if _y.isdigit() and len(_y) == 4:
            dump_year_all_reprts(_corp, _y, with_summary=True)
            sys.exit(0)

    if len(sys.argv) >= 2 and sys.argv[1] == "test" and len(sys.argv) >= 4:
        _corp = sys.argv[2]
        _y = int(sys.argv[3])
        test_corp_code(_corp, years=[_y])
        sys.exit(0)

    if len(sys.argv) >= 4:
        _corp = sys.argv[1]
        _year = sys.argv[2]
        _rc = sys.argv[3]
        _kws = sys.argv[4:] if len(sys.argv) > 4 else ["귀속", "지배", "소유주", "순이익"]
        dump_account_nm_matches(
            _corp,
            _year,
            _rc,
            _kws,
            use_all_api=True,
            income_stmt_only=True,
        )
        dump_account_nm_matches(
            _corp,
            _year,
            _rc,
            _kws,
            use_all_api=True,
            income_stmt_only=False,
        )
        sys.exit(0)

    # 2023년 / 지정 corp_code — fnlttSinglAcnt 원본 계정명 확인
    CORPS = [
        "00111810",
        "00163673",
        "00162993",
        "00164973",
        "00120182",
    ]
    dump_corps_2023(CORPS, reprt_codes=["11011", "11012", "11014", "11013"])
