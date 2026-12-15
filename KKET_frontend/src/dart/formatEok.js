/** 억원 단위 값을 읽기 쉽게: 1조 이상은 '333.6조', 미만은 '6,567억' */
export function formatEok(eok) {
  const abs = Math.abs(eok)
  if (abs >= 10000) {
    const jo = eok / 10000
    return `${jo.toLocaleString('ko-KR', { maximumFractionDigits: abs >= 100000 ? 1 : 2 })}조`
  }
  return `${Math.round(eok).toLocaleString('ko-KR')}억`
}
