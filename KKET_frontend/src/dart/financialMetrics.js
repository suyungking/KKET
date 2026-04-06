/**
 * DART 재무지표 공통 규칙 (DartDetail.vue · dartMapper.xml 과 동일한 개념)
 * EPS = computePerDenominatorNetIncome(최대사업연도 행) ÷ 헤드라인 행 istc_totqy (원/주).
 *
 * [reprtCode 우선순위] 같은 사업연도 안에서 '가장 최신에 가까운' 공시 한 줄을 고를 때:
 *   11011(사업보고) > 11014(3분기) > 11012(반기) > 11013(1분기)
 *   문자열 MAX(reprt_code) 금지 — 11014가 11011보다 앞서 선택되는 오류 방지.
 *
 * [OFS/CFS] 목록에 OFS(별도) 행이 하나라도 있으면 별도만 사용, 없으면 연결(CFS 등) 전부 사용.
 *   SQL 조건검색(TB_DART_SUMMARY)에서도 동일.
 *
 * [성장률] 전년도 같은 reprt_code 행과만 비교 (예: 2024·11014 vs 2023·11014).
 *   전년에 동일 코드가 없으면 성장률 null.
 *
 * [PER 분모] 해당 사업연도 안에서: 11011 당기순이익 우선, 없으면 11013·11012·11014 중
 *   값이 있는 분기 net_income만 합산(단독 분기값 가정 — 누적이면 DART/ETL에서 역산 후 저장 권장).
 *
 * [PBR·ROE·부채비율] '헤드라인' 공시 1행: 최대 사업연도 + 위 reprt 우선순위 1위.
 *   PBR = 시총 / total_equity(헤드라인). ROE = 헤드라인 net_income_parent / total_equity * 100.
 *   지배기업소유주지분 컬럼 생기면 아래 PBR_EQUITY_FIELD만 교체하면 됨.
 */
export const REPRT_PRIORITY = Object.freeze(['11011', '11014', '11012', '11013'])

/** 향후 PBR 분모를 지배지분으로 바꿀 때 사용할 키 (현재는 totalEquity) */
export const PBR_EQUITY_FIELD = 'totalEquity'

export function toNum(v) {
  const n = Number(v)
  return Number.isFinite(n) ? n : null
}

export function reprtRank(reprtCode) {
  const i = REPRT_PRIORITY.indexOf(String(reprtCode))
  return i === -1 ? 99 : i
}

/** 최신 연도 우선, 같은 연도면 reprt 우선순위(숫자 작을수록 우선) */
export function compareRowsByYearThenRepr(a, b) {
  const dy = Number(b.bsnsYear) - Number(a.bsnsYear)
  if (dy !== 0) return dy
  return reprtRank(a.reprtCode) - reprtRank(b.reprtCode)
}

export function sortRowsFinancialOrder(rows) {
  return [...rows].sort(compareRowsByYearThenRepr)
}

/** 전체 기간 중 '헤드라인' 1행 (최대 연도 + 그 연도 내 reprt 우선) */
export function pickHeadlineRow(rows) {
  if (!rows.length) return null
  return sortRowsFinancialOrder(rows)[0]
}

/**
 * PER 분모 순이익(지배기업 귀속) — 프론트/SQL 동일 규칙
 * @returns {{ value: number|null, note: string }}
 */
export function computePerDenominatorNetIncome(rowsSameYear) {
  const by = (code) => rowsSameYear.find((r) => String(r.reprtCode) === code)

  const r11 = by('11011')
  const ni11 = r11 != null ? toNum(r11.netIncomeParent ?? r11.netIncomeTotal) : null
  if (ni11 != null) {
    return { value: ni11, note: '11011 연간 지배기업 귀속 당기순이익' }
  }

  const r13 = by('11013')
  const r12 = by('11012')
  const r14 = by('11014')
  const n13 = r13 != null ? toNum(r13.netIncomeParent ?? r13.netIncomeTotal) : null
  const n12 = r12 != null ? toNum(r12.netIncomeParent ?? r12.netIncomeTotal) : null
  const n14 = r14 != null ? toNum(r14.netIncomeParent ?? r14.netIncomeTotal) : null

  const hasAny = n13 != null || n12 != null || n14 != null
  if (!hasAny) {
    return { value: null, note: '해당 연도 분기·연간 순이익 없음' }
  }

  const sum = (n13 != null ? n13 : 0) + (n12 != null ? n12 : 0) + (n14 != null ? n14 : 0)
  const parts = []
  if (n13 != null) parts.push('1Q')
  if (n12 != null) parts.push('2Q')
  if (n14 != null) parts.push('3Q')
  return { value: sum, note: `11011 미공시 — ${parts.join('+')} 공시 단독 합` }
}

/**
 * 성장률용 전년 동일 reprt (가능하면 동일 fsDiv)
 */
export function findPriorYearSameRepr(rows, headline) {
  if (!headline) return null
  const py = String(Number(headline.bsnsYear) - 1)
  const rc = String(headline.reprtCode)
  const cands = rows.filter((r) => String(r.bsnsYear) === py && String(r.reprtCode) === rc)
  if (!cands.length) return null
  const fd = headline.fsDiv
  if (fd) {
    const sameFs = cands.find((r) => r.fsDiv === fd)
    if (sameFs) return sameFs
  }
  return cands[0]
}

/** ROE·부채비율용 equity (기말, 향후 평균자본은 별도 함수로 확장) */
export function equityForRoe(row) {
  if (!row) return null
  return toNum(row[PBR_EQUITY_FIELD] ?? row.totalEquity)
}
