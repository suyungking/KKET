import { createRouter, createWebHistory } from 'vue-router'
import Homepage from '../home/Homepage.vue'
import Dart from '../dart/Dart.vue'
import DartDetail from '../dart/DartDetail.vue'
import StockDaily from '../stock/StockDaily.vue'
import DailyDetail from '../stock/DailyDetail.vue'
import Compare from '../compare/Compare.vue'

const routes = [
  { path: '/', name: 'home', component: Homepage },
  { path: '/dart', name: 'dart', component: Dart },
  { path: '/dart/:corpCode', name: 'dartDetail', component: DartDetail },
  { path: '/stock', name: 'stockDaily', component: StockDaily },
  { path: '/compare', name: 'compare', component: Compare },
  { path: '/stock/:stockCode', name: 'dailyDetail', component: DailyDetail },
]


export default createRouter({
  history: createWebHistory(),
  routes,
})

