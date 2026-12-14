/** 종목 목록 공통 표시 형식 */
export const formatWon = (v) => (v == null ? '—' : Number(v).toLocaleString('ko-KR'))

export const formatChange = (v) => (v == null ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(2)}%`)

export const signClass = (v) => (v > 0 ? 'sd-up' : v < 0 ? 'sd-down' : '')

export const formatCap = (v) => {
  if (v == null) return '—'
  const eok = v / 1e8
  if (eok >= 10000) return `${(eok / 10000).toLocaleString('ko-KR', { maximumFractionDigits: 1 })}조`
  return `${Math.round(eok).toLocaleString('ko-KR')}억`
}
