/**
 * DART 재무지표 공통 규칙 (DartDetail.vue · dartMapper.xml 과 동일한 개념)
 * EPS = computeTtmNetIncome(헤드라인) ÷ 헤드라인 행 istc_totqy (원/주).
 *
 * [reprtCode 우선순위] 같은 사업연도 안에서 '가장 최신에 가까운' 공시 한 줄을 고를 때:
 *   11011(사업보고) > 11014(3분기) > 11012(반기) > 11013(1분기)
 *   문자열 MAX(reprt_code) 금지 — 11014가 11011보다 앞서 선택되는 오류 방지.
 *
 * [OFS/CFS] 한 종류만 사용: 가장 최신 공시가 있는 쪽, 최신 시점이 같으면 별도(OFS). (pickFsRows)
 *   SQL 조건검색(TB_DART_SUMMARY)에서도 동일.
 *
 * [성장률] 전년도 같은 reprt_code 행과만 비교 (예: 2024·11014 vs 2023·11014).
 *   전년에 동일 코드가 없으면 성장률 null.
 *
 * [PER·ROE 순이익] 최근 4분기 합 (computeTtmNetIncome).
 *
 * [PBR·ROE·부채비율] '헤드라인' 공시 1행: 최대 사업연도 + 위 reprt 우선순위 1위.
 *   PBR = 시총 / total_equity(헤드라인). ROE = 최근 4분기 순이익 / total_equity * 100.
 *   지배기업소유주지분 컬럼 생기면 아래 PBR_EQUITY_FIELD만 교체하면 됨.
 */
export const REPRT_PRIORITY = Object.freeze(['11011', '11014', '11012', '11013'])

/** 향후 PBR 분모를 지배지분으로 바꿀 때 사용할 키 (현재는 totalEquity) */
export const PBR_EQUITY_FIELD = 'totalEquity'

/** 연결/별도 중 한 종류의 행만 반환: 최신 공시가 있는 쪽, 같으면 OFS */
export function pickFsRows(list) {
  const periodKey = (r) => {
    const i = REPRT_PRIORITY.indexOf(String(r.reprtCode))
    const rank = i < 0 ? 0 : REPRT_PRIORITY.length - i
    return Number(r.bsnsYear) * 10 + rank
  }
  let best = null
  for (const r of list) {
    const key = periodKey(r)
    if (!best || key > best.key || (key === best.key && r.fsDiv === 'OFS')) {
      best = { key, fsDiv: r.fsDiv }
    }
  }
  return best ? list.filter((r) => r.fsDiv === best.fsDiv) : []
}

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
 * target 공시 시점의 '최근 4분기 순이익' — 프론트/SQL 동일 규칙.
 * 사업보고(11011)면 그 연간 값, 분기면 전년 연간 + 올해 누적 분기 - 전년 같은 분기(분기값은 3개월치).
 * 필요한 공시가 하나라도 없으면 null. 지배지분이 전부 있으면 지배지분, 아니면 전체 순이익.
 * @param rows 한 종류 fsDiv 행 (pickFsRows 결과)
 * @param target { bsnsYear, reprtCode }
 * @returns {{ value: number|null, note: string }}
 */
export function computeTtmNetIncome(rows, target) {
  if (!target) return { value: null, note: '공시 없음' }
  const year = Number(target.bsnsYear)
  const code = String(target.reprtCode)
  const find = (y, c) => rows.find((r) => Number(r.bsnsYear) === y && String(r.reprtCode) === c)

  let terms
  let note
  if (code === '11011') {
    terms = [[find(year, code), 1]]
    note = `${year}년 연간`
  } else {
    const quarters = ['11013', '11012', '11014']
    const k = quarters.indexOf(code) + 1
    if (!k) return { value: null, note: '알 수 없는 공시 코드' }
    terms = [[find(year - 1, '11011'), 1]]
    for (const q of quarters.slice(0, k)) {
      terms.push([find(year, q), 1], [find(year - 1, q), -1])
    }
    note = `최근 4분기 합 (${year}년 ${k}분기까지)`
  }

  for (const key of ['netIncomeParent', 'netIncomeTotal']) {
    if (terms.every(([row]) => row?.[key] != null)) {
      return { value: terms.reduce((sum, [row, sign]) => sum + sign * Number(row[key]), 0), note }
    }
  }
  return { value: null, note: '최근 4분기 공시가 모두 있지 않음' }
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
