<script setup>
import { ref } from 'vue'

const loading = ref(false)
const data = ref(null)
const error = ref(null)
const batchLoading = ref(false)
const batchStats = ref(null)

const fetchData = async () => {
  console.log('🖱️ [클릭] 데이터 가져오기 버튼 클릭됨')
  
  loading.value = true
  error.value = null
  data.value = null

  console.log('⏳ [요청 시작] API 호출 시작...')
  
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 15000) // 15초

  try {
    const url = '/fast/api/investor-trade?stock_code=005930&date_yyyymmdd=20260108&limit=5'
    console.log('📡 [요청 중] API 호출 URL:', url)
    
    const response = await fetch(url, {
      signal: controller.signal,
    })

    console.log('📥 [응답 받음] HTTP 상태:', response.status, response.statusText)

    if (!response.ok) {
      const text = await response.text().catch(() => '')
      console.error('❌ [에러] API 호출 실패:', response.status, text)
      throw new Error(`API 호출 실패: ${response.status}\n${text}`)
    }

    const result = await response.json()
    console.log('✅ [성공] API 응답 데이터:', result)
    console.log('📊 [데이터] 총 개수:', result.total_count, '반환 개수:', result.returned_count)
    
    data.value = result
    console.log('✨ [완료] 데이터 표시 준비 완료')
  } catch (err) {
    error.value =
      err.name === 'AbortError'
        ? '요청이 15초 이상 걸려 중단됨(백엔드/한국투자 API 확인 필요)'
        : err.message
    console.error('❌ [에러 발생]', err)
  } finally {
    clearTimeout(timer)
    loading.value = false
    console.log('🏁 [종료] 요청 처리 완료')
  }
}

const startBatchFetch = async () => {
  console.log('🖱️ [배치 작업] 배치 수집 시작 버튼 클릭됨')
  
  batchLoading.value = true
  batchStats.value = null
  error.value = null
  
  try {
    const response = await fetch('/fast/api/batch-fetch-trades', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        start_date: '20251022',
        end_date: '20260122',
        skip_existing: true,
        delay_seconds: 10
      })
    })
    
    if (!response.ok) {
      const text = await response.text().catch(() => '')
      throw new Error(`배치 작업 실패: ${response.status}\n${text}`)
    }
    
    const result = await response.json()
    console.log('✅ [배치 작업] 완료:', result)
    batchStats.value = result.stats
  } catch (err) {
    error.value = err.message
    console.error('❌ [배치 작업] 에러:', err)
  } finally {
    batchLoading.value = false
  }
}

</script>

<template>
  <div class="container">
    <h1>KIS API 데이터 조회</h1>
    
    <div class="button-group">
      <button 
        @click="fetchData" 
        :disabled="loading || batchLoading"
        class="fetch-button"
      >
        {{ loading ? '로딩 중...' : '데이터 가져오기 (테스트)' }}
      </button>
      
      <button 
        @click="startBatchFetch" 
        :disabled="loading || batchLoading"
        class="batch-button"
      >
        {{ batchLoading ? '배치 수집 중...' : '🚀 배치 수집 시작 (3개월치)' }}
      </button>
    </div>
    
    <div v-if="error" class="error-message">
      <p>❌ 에러: {{ error }}</p>
    </div>
    
    <div v-if="data && data.success" class="data-container">
      <div class="info">
        <p>📊 총 데이터 개수: {{ data.total_count }}개</p>
        <p>📋 반환된 데이터: {{ data.returned_count }}개</p>
      </div>
      
      <div class="data-list">
        <div 
          v-for="(item, index) in data.data" 
          :key="index" 
          class="data-item"
        >
          <h3>데이터 {{ index + 1 }}</h3>
          <pre>{{ JSON.stringify(item, null, 2) }}</pre>
        </div>
      </div>
    </div>
    
    <div v-else-if="data && !data.success" class="error-message">
      <p>⚠️ {{ data.message }}</p>
    </div>
    
    <!-- 배치 작업 결과 -->
    <div v-if="batchStats" class="batch-stats">
      <h2>📊 배치 작업 결과</h2>
      <div class="stats-grid">
        <div class="stat-item">
          <span class="stat-label">처리된 종목:</span>
          <span class="stat-value">{{ batchStats.processed_stocks }} / {{ batchStats.total_stocks }}</span>
        </div>
        <div class="stat-item">
          <span class="stat-label">처리된 날짜:</span>
          <span class="stat-value">{{ batchStats.processed_dates }}일</span>
        </div>
        <div class="stat-item">
          <span class="stat-label">스킵된 날짜:</span>
          <span class="stat-value">{{ batchStats.skipped_dates }}일</span>
        </div>
        <div class="stat-item">
          <span class="stat-label">저장된 entries:</span>
          <span class="stat-value">{{ batchStats.saved_entries }}건</span>
        </div>
        <div class="stat-item" v-if="batchStats.errors && batchStats.errors.length > 0">
          <span class="stat-label">에러:</span>
          <span class="stat-value error">{{ batchStats.errors.length }}건</span>
        </div>
      </div>
      <div v-if="batchStats.errors && batchStats.errors.length > 0" class="error-list">
        <h3>에러 목록:</h3>
        <ul>
          <li v-for="(err, idx) in batchStats.errors.slice(0, 10)" :key="idx">{{ err }}</li>
          <li v-if="batchStats.errors.length > 10">... 외 {{ batchStats.errors.length - 10 }}건</li>
        </ul>
      </div>
    </div>
  </div>
</template>

<style scoped>
.container {
  max-width: 1200px;
  margin: 0 auto;
  padding: 2rem;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
}

h1 {
  color: #2c3e50;
  margin-bottom: 2rem;
  text-align: center;
}

.button-group {
  display: flex;
  gap: 1rem;
  justify-content: center;
  margin-bottom: 2rem;
}

.fetch-button,
.batch-button {
  color: white;
  border: none;
  padding: 12px 24px;
  font-size: 16px;
  font-weight: 600;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.3s ease;
}

.fetch-button {
  background-color: #42b883;
}

.batch-button {
  background-color: #646cff;
}

.fetch-button:hover:not(:disabled),
.batch-button:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
}

.fetch-button:disabled,
.batch-button:disabled {
  background-color: #ccc;
  cursor: not-allowed;
  transform: none;
}

.fetch-button:hover:not(:disabled) {
  background-color: #35a372;
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(66, 184, 131, 0.3);
}

.fetch-button:disabled {
  background-color: #ccc;
  cursor: not-allowed;
  transform: none;
}

.error-message {
  background-color: #fee;
  border: 1px solid #fcc;
  border-radius: 8px;
  padding: 1rem;
  margin: 1rem 0;
  color: #c33;
}

.data-container {
  margin-top: 2rem;
}

.info {
  background-color: #f0f9ff;
  border: 1px solid #bae6fd;
  border-radius: 8px;
  padding: 1rem;
  margin-bottom: 1.5rem;
}

.info p {
  margin: 0.5rem 0;
  color: #0369a1;
  font-weight: 500;
}

.data-list {
  display: grid;
  gap: 1.5rem;
}

.data-item {
  background-color: #f9fafb;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 1.5rem;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}

.data-item h3 {
  margin-top: 0;
  margin-bottom: 1rem;
  color: #1f2937;
  font-size: 1.2rem;
}

.data-item pre {
  background-color: #1e1e1e;
  color: #d4d4d4;
  padding: 1rem;
  border-radius: 4px;
  overflow-x: auto;
  font-size: 14px;
  line-height: 1.5;
  margin: 0;
}

.batch-stats {
  margin-top: 2rem;
  background-color: #f0f9ff;
  border: 1px solid #bae6fd;
  border-radius: 8px;
  padding: 1.5rem;
}

.batch-stats h2 {
  margin-top: 0;
  color: #0369a1;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 1rem;
  margin-top: 1rem;
}

.stat-item {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.stat-label {
  font-size: 14px;
  color: #64748b;
  font-weight: 500;
}

.stat-value {
  font-size: 20px;
  color: #0369a1;
  font-weight: 700;
}

.stat-value.error {
  color: #dc2626;
}

.error-list {
  margin-top: 1.5rem;
  padding-top: 1.5rem;
  border-top: 1px solid #bae6fd;
}

.error-list h3 {
  color: #dc2626;
  font-size: 16px;
  margin-bottom: 0.5rem;
}

.error-list ul {
  list-style: none;
  padding: 0;
  margin: 0;
}

.error-list li {
  padding: 0.5rem;
  background-color: #fee;
  border-radius: 4px;
  margin-bottom: 0.5rem;
  font-size: 14px;
  color: #991b1b;
}
</style>
