package com.kket.dart.service;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.springframework.beans.BeanUtils;
import org.springframework.stereotype.Service;

import com.kket.dart.DAO.DartDAO;
import com.kket.dart.DTO.CompanyDTO;
import com.kket.dart.DTO.DartDTO;
import com.kket.dart.DTO.SupplyCondition;
import com.kket.dart.DTO.SupplySummaryDTO;
import com.kket.page.PageResponseVO;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class DartService {
    private final DartDAO dartDAO;

    public PageResponseVO<DartDTO> getCompanies(int pageNo, int size, String searchValue,
            Double perMin, Double perMax, Double pbrMin, Double pbrMax,
            Double roeMin, Double roeMax, Double debtRatioMin, Double debtRatioMax,
            Double revenueGrowthMin, Double revenueGrowthMax,
            Double netIncomeGrowthMin, Double netIncomeGrowthMax,
            SupplyCondition supply) {
        int safePage = Math.max(pageNo, 1);
        int safeSize = Math.max(size, 1);
        int start = (safePage - 1) * safeSize;
        String keyword = (searchValue == null) ? "" : searchValue.trim();

        Map<String, Object> params = new HashMap<>();
        params.put("start", start);
        params.put("size", safeSize);
        params.put("searchValue", keyword);
        params.put("perMin", perMin);
        params.put("perMax", perMax);
        params.put("pbrMin", pbrMin);
        params.put("pbrMax", pbrMax);
        params.put("roeMin", roeMin);
        params.put("roeMax", roeMax);
        params.put("debtRatioMin", debtRatioMin);
        params.put("debtRatioMax", debtRatioMax);
        params.put("revenueGrowthMin", revenueGrowthMin);
        params.put("revenueGrowthMax", revenueGrowthMax);
        params.put("netIncomeGrowthMin", netIncomeGrowthMin);
        params.put("netIncomeGrowthMax", netIncomeGrowthMax);

        boolean useCondition = (perMin != null || perMax != null || pbrMin != null || pbrMax != null
                || roeMin != null || roeMax != null || debtRatioMin != null || debtRatioMax != null
                || revenueGrowthMin != null || revenueGrowthMax != null
                || netIncomeGrowthMin != null || netIncomeGrowthMax != null);

        Set<String> investors = parseInvestors(supply.getSupplyInvestors());
        useCondition = useCondition || !investors.isEmpty();

        int totalCount;
        List<DartDTO> list;
        if (useCondition) {
            List<DartDTO> matched = dartDAO.selectCompaniesWithCondition(params);
            matched = applySupply(matched, supply, investors);
            totalCount = matched.size();
            int from = Math.min(start, totalCount);
            list = new ArrayList<>(matched.subList(from, Math.min(from + safeSize, totalCount)));
        } else {
            totalCount = dartDAO.countCompanies(params);
            list = dartDAO.selectCompanies(params);
        }
        return new PageResponseVO<>(safePage, list, totalCount, safeSize);
    }

    private static final Set<String> INVESTOR_KEYS = Set.of("foreign", "inst", "pension", "person");
    private static final int STREAK_WINDOW_DAYS = 60;

    private Set<String> parseInvestors(String raw) {
        Set<String> keys = new LinkedHashSet<>();
        if (raw != null) {
            for (String key : raw.split(",")) {
                if (INVESTOR_KEYS.contains(key.trim())) {
                    keys.add(key.trim());
                }
            }
        }
        return keys;
    }

    private record CachedSupply(Map<String, SupplySummaryDTO> rows, long loadedAt) {
    }

    private static final long SUPPLY_CACHE_MILLIS = 10 * 60 * 1000L;
    private final Map<String, CachedSupply> supplyCache = new ConcurrentHashMap<>();

    /** 전 종목 수급 합계는 10초 안팎 걸리므로 (기준일, 기간)별로 10분간 재사용 */
    private synchronized Map<String, SupplySummaryDTO> supplySummaries(LocalDate baseDate, int days) {
        String key = baseDate + "/" + days;
        CachedSupply cached = supplyCache.get(key);
        if (cached != null && System.currentTimeMillis() - cached.loadedAt() < SUPPLY_CACHE_MILLIS) {
            return cached.rows();
        }
        Map<String, SupplySummaryDTO> rows = dartDAO
                .selectSupplySummary(baseDate,
                        dartDAO.selectTradeDateBack(baseDate, days),
                        dartDAO.selectTradeDateBack(baseDate, STREAK_WINDOW_DAYS))
                .stream()
                .collect(Collectors.toMap(SupplySummaryDTO::getStockCode, Function.identity()));
        supplyCache.put(key, new CachedSupply(rows, System.currentTimeMillis()));
        return rows;
    }

    /** 재무 조건을 통과한 목록에 수급 값을 붙이고, 수급 조건 필터와 정렬을 적용 */
    private List<DartDTO> applySupply(List<DartDTO> stocks, SupplyCondition supply, Set<String> investors) {
        LocalDate baseDate = dartDAO.selectSupplyBaseDate();
        if (baseDate == null) {
            return investors.isEmpty() ? stocks : new ArrayList<>();
        }
        int days = supply.getSupplyDays() == null ? 20 : supply.getSupplyDays();
        if (days != 5 && days != 60) {
            days = 20;
        }
        Map<String, SupplySummaryDTO> summaries = supplySummaries(baseDate, days);

        List<DartDTO> result = new ArrayList<>();
        for (DartDTO stock : stocks) {
            SupplySummaryDTO summary = summaries.get(stock.getStockCode());
            if (summary != null) {
                BeanUtils.copyProperties(summary, stock);
            }
            stock.setSupplyBaseDate(baseDate.toString());
            boolean pass = investors.stream().allMatch(key -> passes(summary, key, supply));
            if (pass) {
                result.add(stock);
            }
        }

        // 원래 순서(종목코드)를 유지한 채 금액 큰 순, 값이 없으면 뒤로
        if ("foreign".equals(supply.getSupplySort())) {
            result.sort(Comparator.comparing(DartDTO::getForeignAmt, Comparator.nullsLast(Comparator.reverseOrder())));
        } else if ("pension".equals(supply.getSupplySort())) {
            result.sort(Comparator.comparing(DartDTO::getPensionAmt, Comparator.nullsLast(Comparator.reverseOrder())));
        }
        return result;
    }

    /** 금액·연속일 조건이 모두 비어 있으면 '순매수(금액 > 0)'로 판정 */
    private boolean passes(SupplySummaryDTO s, String key, SupplyCondition c) {
        if (s == null) {
            return false;
        }
        Long amount = switch (key) {
            case "foreign" -> s.getForeignAmt();
            case "inst" -> s.getInstAmt();
            case "pension" -> s.getPensionAmt();
            default -> s.getPersonAmt();
        };
        Integer streak = switch (key) {
            case "foreign" -> s.getForeignStreak();
            case "inst" -> s.getInstStreak();
            case "pension" -> s.getPensionStreak();
            default -> s.getPersonStreak();
        };
        Double amountMin = c.getSupplyAmountMin();
        Integer streakMin = c.getSupplyStreakMin();
        if (amountMin != null && (amount == null || amount < amountMin * 100_000_000d)) {
            return false;
        }
        if (streakMin != null && (streak == null || streak < streakMin)) {
            return false;
        }
        return amountMin != null || streakMin != null || (amount != null && amount > 0);
    }

    public List<CompanyDTO> getDetailsByCorpCode(String corpCode) {
        List<CompanyDTO> rows = dartDAO.selectDetailsByCorpCode(corpCode);
        return rows != null ? rows : Collections.emptyList();
    }
}
