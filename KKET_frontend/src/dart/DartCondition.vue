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
  netIncomeGrowthMax: ''
})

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
      if (v != null && v !== '') base[key] = v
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
  condition.value = next
  selectedPresetId.value = preset.id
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
            최근 재무 기준으로 지표를 계산해 필터합니다. (비워두면 해당 조건 미적용)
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
          <div class="condition-row">
            <label>PER</label>
            <input v-model.number="condition.perMin" type="number" placeholder="최소" step="0.1" />
            <span>~</span>
            <input v-model.number="condition.perMax" type="number" placeholder="최대" step="0.1" />
          </div>
          <div class="condition-row">
            <label>PBR</label>
            <input v-model.number="condition.pbrMin" type="number" placeholder="최소" step="0.1" />
            <span>~</span>
            <input v-model.number="condition.pbrMax" type="number" placeholder="최대" step="0.1" />
          </div>
          <div class="condition-row">
            <label>ROE(%)</label>
            <input v-model.number="condition.roeMin" type="number" placeholder="최소" step="0.1" />
            <span>~</span>
            <input v-model.number="condition.roeMax" type="number" placeholder="최대" step="0.1" />
          </div>
          <div class="condition-row">
            <label>부채비율(%)</label>
            <input v-model.number="condition.debtRatioMin" type="number" placeholder="최소" step="0.1" />
            <span>~</span>
            <input v-model.number="condition.debtRatioMax" type="number" placeholder="최대" step="0.1" />
          </div>
          <div class="condition-row">
            <label>매출성장률(%)</label>
            <input v-model.number="condition.revenueGrowthMin" type="number" placeholder="최소" step="0.1" />
            <span>~</span>
            <input v-model.number="condition.revenueGrowthMax" type="number" placeholder="최대" step="0.1" />
          </div>
          <div class="condition-row">
            <label>순이익성장률(%)</label>
            <input v-model.number="condition.netIncomeGrowthMin" type="number" placeholder="최소" step="0.1" />
            <span>~</span>
            <input v-model.number="condition.netIncomeGrowthMax" type="number" placeholder="최대" step="0.1" />
          </div>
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
  background: #fff;
  border-radius: 12px;
  width: 100%;
  min-width: 0;
  max-width: 640px;
  box-shadow: 0 22px 45px rgba(15, 23, 42, 0.25);
  overflow: hidden;
  max-height: min(92vh, 900px);
  display: flex;
  flex-direction: column;
}

.condition-header {
  padding: 20px 24px 12px;
  border-bottom: 1px solid #e5e7eb;
  flex-shrink: 0;
}

.condition-header h2 {
  margin: 0 0 8px;
  font-size: 18px;
  color: #111827;
}

.condition-desc {
  margin: 0 0 8px;
  font-size: 13px;
  color: #6b7280;
  line-height: 1.4;
}

.condition-disclaimer {
  margin: 0;
  font-size: 11px;
  color: #9ca3af;
  line-height: 1.45;
}

.preset-section {
  padding: 14px 24px 16px;
  border-bottom: 1px solid #e5e7eb;
  background: #fff;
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
  color: #374151;
  text-transform: none;
  letter-spacing: 0.02em;
}

.preset-clear {
  border: none;
  background: none;
  font-size: 12px;
  font-weight: 600;
  color: #6b7280;
  cursor: pointer;
  padding: 4px 6px;
  border-radius: 6px;
}

.preset-clear:hover {
  color: #2563eb;
  background: #eff6ff;
}

.preset-chips {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.preset-chip {
  display: flex;
  align-items: center;
  justify-content: flex-start;
  text-align: left;
  padding: 10px 14px;
  border-radius: 10px;
  border: 1px solid #e5e7eb;
  background: #f9fafb;
  cursor: pointer;
  font-size: 14px;
  font-weight: 700;
  color: #111827;
  transition:
    border-color 0.12s ease,
    background 0.12s ease,
    box-shadow 0.12s ease;
}

.preset-chip:hover {
  border-color: #93c5fd;
  background: #eff6ff;
}

.preset-chip--active {
  border-color: #2563eb;
  background: #eff6ff;
  box-shadow: 0 0 0 1px rgba(37, 99, 235, 0.25);
}

.condition-body {
  padding: 18px 24px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  background: #f9fafb;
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
  flex: 0 0 120px;
  font-size: 14px;
  color: #374151;
  font-weight: 500;
}

.condition-row input {
  flex: 1;
  padding: 9px 11px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  font-size: 14px;
  background: #fff;
  color: #111827;
  letter-spacing: 0.02em;
  box-shadow: 0 1px 0 rgba(15, 23, 42, 0.04);
}

.condition-row input:hover {
  border-color: #d1d5db;
}

.condition-row span {
  flex: 0 0 16px;
  text-align: center;
  color: #9ca3af;
  font-size: 13px;
}

.condition-row input::placeholder {
  color: #9ca3af;
}

.condition-row input:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.15);
}

.condition-footer {
  padding: 16px 24px 20px;
  border-top: 1px solid #e5e7eb;
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  flex-shrink: 0;
  background: #fff;
}

.btn-cancel,
.btn-apply {
  padding: 10px 20px;
  border-radius: 8px;
  font-size: 14px;
  cursor: pointer;
}

.btn-cancel {
  background: #f3f4f6;
  border: 1px solid #e5e7eb;
  color: #374151;
}

.btn-cancel:hover {
  background: #e5e7eb;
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
</style>
