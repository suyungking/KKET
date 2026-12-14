<script setup>
import { ref, watch } from 'vue'

const props = defineProps({
  show: { type: Boolean, default: false },
  /** 목록에 이미 적용된 조건 — 모달을 열 때 폼에 반영 */
  initialCondition: { type: Object, default: null }
})

const emit = defineEmits(['apply', 'cancel'])

const emptyCondition = () => ({
  perMin: '',
  perMax: '',
  pbrMin: '',
  pbrMax: '',
  roeMin: '',
  roeMax: '',
  debtRatioMin: '',
  debtRatioMax: '',
  revenueGrowthMin: '',
  revenueGrowthMax: '',
  netIncomeGrowthMin: '',
  netIncomeGrowthMax: '',
  supplyDays: 20,
  supplyInvestors: [],
  supplyAmountMin: '',
  supplyStreakMin: ''
})

const SUPPLY_DAYS = [5, 20, 60]
const SUPPLY_INVESTORS = [
  { key: 'foreign', label: '외국인' },
  { key: 'pension', label: '연기금' },
  { key: 'person', label: '개인' }
]
const SUPPLY_KEYS = ['supplyDays', 'supplyInvestors', 'supplyAmountMin', 'supplyStreakMin']

/**
 * 저서·발언 등을 바탕으로 한 단순화 스크리너 범위 (실제 투자 기준과 다를 수 있음)
 * 비어 있는 항목은 API에서 조건 미적용과 동일
 */
const INVESTOR_PRESETS = [
  {
    id: 'graham',
    name: '벤저민 그레이엄',
    values: {
      perMax: 15,
      pbrMax: 1.5,
      roeMin: 10,
      debtRatioMax: 50
    }
  },
  {
    id: 'buffett',
    name: '워렌 버핏',
    values: {
      perMax: 18,
      pbrMax: 2.5,
      roeMin: 15,
      debtRatioMax: 65,
      revenueGrowthMin: 5,
      netIncomeGrowthMin: 5
    }
  },
  {
    id: 'lynch',
    name: '피터 린치',
    values: {
      perMax: 25,
      pbrMax: 3,
      roeMin: 12,
      debtRatioMax: 85,
      revenueGrowthMin: 8,
      netIncomeGrowthMin: 8
    }
  }
]

const condition = ref(emptyCondition())
const selectedPresetId = ref('')

const mergeInitialIntoForm = () => {
  const base = emptyCondition()
  const init = props.initialCondition
  if (init && typeof init === 'object') {
    Object.keys(base).forEach((key) => {
      const v = init[key]
      if (v == null || v === '') return
      base[key] = key === 'supplyInvestors'
        ? String(v).split(',').filter((k) => SUPPLY_INVESTORS.some((i) => i.key === k))
        : v
    })
  }
  condition.value = base
  selectedPresetId.value = ''
}

watch(() => props.show, (visible) => {
  if (!visible) return
  mergeInitialIntoForm()
})

const applyInvestorPreset = (preset) => {
  const next = emptyCondition()
  Object.assign(next, preset.values)
  // 프리셋은 재무 조건만 바꾸고 수급 선택은 유지
  SUPPLY_KEYS.forEach((key) => {
    next[key] = condition.value[key]
  })
  condition.value = next
  selectedPresetId.value = preset.id
}

const toggleInvestor = (key) => {
  const list = condition.value.supplyInvestors
  condition.value.supplyInvestors = list.includes(key)
    ? list.filter((k) => k !== key)
    : [...list, key]
}

const clearPresetSelection = () => {
  selectedPresetId.value = ''
}

const onConditionInput = () => {
  selectedPresetId.value = ''
}

const apply = () => {
  const out = {}
  const set = (key, val) => {
    const v = val === '' || val == null ? null : Number(val)
    if (v != null && !Number.isNaN(v)) out[key] = v
  }
  set('perMin', condition.value.perMin)
  set('perMax', condition.value.perMax)
  set('pbrMin', condition.value.pbrMin)
  set('pbrMax', condition.value.pbrMax)
  set('roeMin', condition.value.roeMin)
  set('roeMax', condition.value.roeMax)
  set('debtRatioMin', condition.value.debtRatioMin)
  set('debtRatioMax', condition.value.debtRatioMax)
  set('revenueGrowthMin', condition.value.revenueGrowthMin)
  set('revenueGrowthMax', condition.value.revenueGrowthMax)
  set('netIncomeGrowthMin', condition.value.netIncomeGrowthMin)
  set('netIncomeGrowthMax', condition.value.netIncomeGrowthMax)
  // 투자자를 고른 경우에만 수급 조건 적용
  if (condition.value.supplyInvestors.length) {
    out.supplyInvestors = condition.value.supplyInvestors.join(',')
    out.supplyDays = condition.value.supplyDays
    set('supplyAmountMin', condition.value.supplyAmountMin)
    set('supplyStreakMin', condition.value.supplyStreakMin)
  }
  emit('apply', out)
}

const cancel = () => {
  emit('cancel')
}
</script>

<template>
  <Teleport to="body">
    <div v-if="show" class="condition-overlay" @click.self="cancel">
      <div class="condition-modal">
        <div class="condition-header">
          <h2>조건 스크리너</h2>
          <p class="condition-desc">
            최근 재무와 수급 기준으로 필터합니다. (비워두면 해당 조건 미적용)
          </p>
          <p class="condition-disclaimer">
            아래 인물 프리셋은 대표적인 투자 철학을 숫자 범위로 단순화한 예시이며, 실제 투자 판단을 대신하지 않습니다.
          </p>
        </div>

        <div class="preset-section">
          <div class="preset-head">
            <span class="preset-head__label">투자 스타일 프리셋</span>
            <button
              v-if="selectedPresetId"
              type="button"
              class="preset-clear"
              @click="clearPresetSelection"
            >
              선택 해제
            </button>
          </div>
          <div class="preset-chips">
            <button
              v-for="p in INVESTOR_PRESETS"
              :key="p.id"
              type="button"
              class="preset-chip"
              :class="{ 'preset-chip--active': selectedPresetId === p.id }"
              @click="applyInvestorPreset(p)"
            >
              {{ p.name }}
            </button>
          </div>
        </div>

        <div class="condition-body" @input="onConditionInput">
          <section class="condition-col">
          <p class="section-label">재무 조건</p>
          <div class="condition-row">
            <label>PER</label>
            <input v-model.number="condition.perMin" type="number" placeholder="최소" step="0.1" />
            <span>~</span>
            <input v-model.number="condition.perMax" type="number" placeholder="최대" step="0.1" />
          </div>
          <p class="row-hint">보통 10배 이하면 저평가, 20배 이상이면 높은 편</p>
          <div class="condition-row">
            <label>PBR</label>
            <input v-model.number="condition.pbrMin" type="number" placeholder="최소" step="0.1" />
            <span>~</span>
            <input v-model.number="condition.pbrMax" type="number" placeholder="최대" step="0.1" />
          </div>
          <p class="row-hint">1배 미만이면 장부상 순자산보다 싸게 거래</p>
          <div class="condition-row">
            <label>ROE(%)</label>
            <input v-model.number="condition.roeMin" type="number" placeholder="최소" step="0.1" />
            <span>~</span>
            <input v-model.number="condition.roeMax" type="number" placeholder="최대" step="0.1" />
          </div>
          <p class="row-hint">10% 이상 양호, 15% 이상 우수 · 최근 4분기 순이익 기준</p>
          <div class="condition-row">
            <label>부채비율(%)</label>
            <input v-model.number="condition.debtRatioMin" type="number" placeholder="최소" step="0.1" />
            <span>~</span>
            <input v-model.number="condition.debtRatioMax" type="number" placeholder="최대" step="0.1" />
          </div>
          <p class="row-hint">100% 이하면 안정적, 200% 이상은 주의</p>
          <div class="condition-row">
            <label>매출성장률(%)</label>
            <input v-model.number="condition.revenueGrowthMin" type="number" placeholder="최소" step="0.1" />
            <span>~</span>
            <input v-model.number="condition.revenueGrowthMax" type="number" placeholder="최대" step="0.1" />
          </div>
          <p class="row-hint">전년 같은 기간 대비 · 10% 이상이면 높은 편</p>
          <div class="condition-row">
            <label>순이익성장률(%)</label>
            <input v-model.number="condition.netIncomeGrowthMin" type="number" placeholder="최소" step="0.1" />
            <span>~</span>
            <input v-model.number="condition.netIncomeGrowthMax" type="number" placeholder="최대" step="0.1" />
          </div>
          <p class="row-hint">전년 같은 기간 대비 · 플러스면 이익 증가</p>

          </section>

          <section class="condition-col condition-col--supply">
          <p class="section-label">수급 조건</p>
          <div class="condition-row">
            <label>투자자</label>
            <div class="chip-group">
              <button
                v-for="inv in SUPPLY_INVESTORS"
                :key="inv.key"
                type="button"
                class="chip"
                :class="{ 'chip--on': condition.supplyInvestors.includes(inv.key) }"
                :aria-pressed="condition.supplyInvestors.includes(inv.key)"
                @click="toggleInvestor(inv.key)"
              >
                {{ inv.label }}
              </button>
            </div>
          </div>
          <div class="condition-row">
            <label>기간(거래일)</label>
            <div class="chip-group">
              <button
                v-for="d in SUPPLY_DAYS"
                :key="d"
                type="button"
                class="chip"
                :class="{ 'chip--on': condition.supplyDays === d }"
                :aria-pressed="condition.supplyDays === d"
                @click="condition.supplyDays = d"
              >
                {{ d }}일
              </button>
            </div>
          </div>
          <div class="condition-row">
            <label>순매수(억 원)</label>
            <input v-model.number="condition.supplyAmountMin" type="number" placeholder="이상" step="1" />
          </div>
          <div class="condition-row">
            <label>연속 순매수(일)</label>
            <input v-model.number="condition.supplyStreakMin" type="number" placeholder="이상" min="1" max="60" step="1" />
          </div>
          <p class="section-hint">
            투자자를 골라야 수급 조건이 적용됩니다. 여러 명을 고르면 모두 만족하는 종목만 나옵니다.
            금액과 연속일을 비우면 '순매수'인 종목을 찾습니다.
          </p>
          </section>
        </div>

        <div class="condition-footer">
          <button type="button" class="btn-cancel" @click="cancel">취소</button>
          <button type="button" class="btn-apply" @click="apply">적용</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.condition-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 1rem;
  box-sizing: border-box;
}

.condition-modal {
  background: #1b1b1f;
  border-radius: 12px;
  width: 100%;
  min-width: 0;
  max-width: 880px;
  box-shadow: 0 22px 45px rgba(15, 23, 42, 0.25);
  overflow: hidden;
  max-height: min(92vh, 900px);
  display: flex;
  flex-direction: column;
}

.condition-header {
  padding: 20px 24px 12px;
  border-bottom: 1px solid #2e2e34;
  flex-shrink: 0;
}

.condition-header h2 {
  margin: 0 0 8px;
  font-size: 18px;
  color: #f4f4f5;
}

.condition-desc {
  margin: 0 0 8px;
  font-size: 13px;
  color: #9a9aa3;
  line-height: 1.4;
}

.condition-disclaimer {
  margin: 0;
  font-size: 11px;
  color: #7c7c86;
  line-height: 1.45;
}

.preset-section {
  padding: 14px 24px 16px;
  border-bottom: 1px solid #2e2e34;
  background: #1b1b1f;
  flex-shrink: 0;
}

.preset-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}

.preset-head__label {
  font-size: 12px;
  font-weight: 700;
  color: #d4d4d8;
  text-transform: none;
  letter-spacing: 0.02em;
}

.preset-clear {
  border: none;
  background: none;
  font-size: 12px;
  font-weight: 600;
  color: #9a9aa3;
  cursor: pointer;
  padding: 4px 6px;
  border-radius: 6px;
}

.preset-clear:hover {
  color: #60a5fa;
  background: #1d2a44;
}

.condition-col {
  display: flex;
  flex-direction: column;
  gap: 12px;
  align-self: stretch;
  padding: 16px;
  background: #232328;
  border: 1px solid #34343b;
  border-radius: 12px;
}

.section-label {
  margin: 0;
  padding-left: 9px;
  border-left: 3px solid #2563eb;
  font-size: 14px;
  font-weight: 700;
  color: #f4f4f5;
}

.condition-col--supply .section-label {
  border-left-color: #facc15;
}

.row-hint {
  margin: -8px 0 0 114px;
  font-size: 11px;
  line-height: 1.35;
  color: #8b8b95;
}

.section-hint {
  margin: 0;
  font-size: 11px;
  line-height: 1.5;
  color: #9a9aa3;
}

.chip-group {
  flex: 1;
  display: flex;
  gap: 6px;
}

.chip {
  flex: 1;
  padding: 8px 0;
  border: 1px solid #2e2e34;
  border-radius: 8px;
  background: #1b1b1f;
  font-size: 13px;
  color: #d4d4d8;
  cursor: pointer;
}

.chip--on {
  border-color: #2563eb;
  background: #1d2a44;
  color: #f4f4f5;
  font-weight: 700;
}

.preset-chips {
  display: flex;
  gap: 8px;
}

.preset-chip {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 10px 14px;
  border-radius: 10px;
  border: 1px solid #2e2e34;
  background: #232328;
  cursor: pointer;
  font-size: 14px;
  font-weight: 700;
  color: #f4f4f5;
  transition:
    border-color 0.12s ease,
    background 0.12s ease,
    box-shadow 0.12s ease;
}

.preset-chip:hover {
  border-color: #3b5f9e;
  background: #1d2a44;
}

.preset-chip--active {
  border-color: #2563eb;
  background: #1d2a44;
  box-shadow: 0 0 0 1px rgba(37, 99, 235, 0.25);
}

.condition-body {
  padding: 16px 24px 20px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  align-items: start;
  background: #1b1b1f;
  overflow-y: auto;
  flex: 1;
  min-height: 0;
}

.condition-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.condition-row label {
  flex: 0 0 104px;
  font-size: 13px;
  color: #e4e4e7;
  font-weight: 600;
}

.condition-row input {
  flex: 1;
  width: 0;
  min-width: 0;
  padding: 9px 11px;
  border: 1px solid #2e2e34;
  border-radius: 8px;
  font-size: 14px;
  background: #1b1b1f;
  color: #f4f4f5;
  letter-spacing: 0.02em;
  box-shadow: 0 1px 0 rgba(15, 23, 42, 0.04);
}

/* 값이 들어간 조건은 한눈에 보이게 */
.condition-row input:not(:placeholder-shown) {
  border-color: #2563eb;
  background: #1d2a44;
  font-weight: 700;
}

.condition-row input:hover {
  border-color: #3f3f46;
}

.condition-row span {
  flex: 0 0 16px;
  text-align: center;
  color: #7c7c86;
  font-size: 13px;
}

.condition-row input::placeholder {
  color: #7c7c86;
}

.condition-row input:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.15);
}

.condition-footer {
  padding: 16px 24px 20px;
  border-top: 1px solid #2e2e34;
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  flex-shrink: 0;
  background: #1b1b1f;
}

.btn-cancel,
.btn-apply {
  padding: 10px 20px;
  border-radius: 8px;
  font-size: 14px;
  cursor: pointer;
}

.btn-cancel {
  background: #2a2a30;
  border: 1px solid #2e2e34;
  color: #d4d4d8;
}

.btn-cancel:hover {
  background: #34343b;
}

.btn-apply {
  background: #2563eb;
  border: 1px solid #2563eb;
  color: #fff;
}

.btn-apply:hover {
  background: #1d4ed8;
}

@media (min-width: 520px) {
  .condition-modal {
    min-width: 520px;
  }
}

@media (max-width: 760px) {
  .condition-body {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
