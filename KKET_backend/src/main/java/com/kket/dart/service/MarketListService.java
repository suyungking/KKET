package com.kket.dart.service;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.springframework.stereotype.Service;

import com.kket.dart.DAO.DartDAO;
import com.kket.dart.DTO.DartDTO;
import com.kket.dart.DTO.MarketRowDTO;
import com.kket.dart.DTO.PricePointDTO;
import com.kket.dart.DTO.SupplySummaryDTO;
import com.kket.page.PageResponseVO;

import lombok.RequiredArgsConstructor;

/** 재무·수급 종목 목록. 전 종목 요약을 만들어 10분간 재사용하고, 검색·정렬·페이징은 메모리에서 처리 */
@Service
@RequiredArgsConstructor
public class MarketListService {
    private static final long CACHE_MILLIS = 10 * 60 * 1000L;
    private static final int SPARK_DAYS = 20;
    private static final int SUPPLY_DAYS = 5;

    private final DartDAO dartDAO;

    private List<MarketRowDTO> cache;
    private long loadedAt;

    /** type: fin(DART 고유번호가 있는 종목) / supply(최근 20거래일 가격이 있는 종목. 기준일 가격이 없으면 가격 칸은 비움) */
    public PageResponseVO<MarketRowDTO> getList(String type, int pageNo, int size, String searchValue,
            String sort, String dir) {
        int safePage = Math.max(pageNo, 1);
        int safeSize = Math.min(Math.max(size, 1), 100);
        String keyword = searchValue == null ? "" : searchValue.trim().toLowerCase();
        boolean fin = !"supply".equals(type);

        List<MarketRowDTO> matched = rows().stream()
                .filter(r -> fin ? r.getCorpCode() != null && !r.getCorpCode().isBlank()
                        : r.getSpark() != null && !r.getSpark().isEmpty())
                .filter(r -> keyword.isEmpty() || contains(r.getStockCode(), keyword)
                        || contains(r.getStockName(), keyword) || contains(r.getCorpCode(), keyword))
                .sorted(comparator(sort, "asc".equals(dir)))
                .collect(Collectors.toList());

        int from = Math.min((safePage - 1) * safeSize, matched.size());
        List<MarketRowDTO> page = new ArrayList<>(matched.subList(from, Math.min(from + safeSize, matched.size())));
        return new PageResponseVO<>(safePage, page, matched.size(), safeSize);
    }

    private static boolean contains(String value, String keyword) {
        return value != null && value.toLowerCase().contains(keyword);
    }

    /** 값이 없는 종목은 방향과 상관없이 뒤로. 적자 PER·음수 PBR 도 낮은 순에서는 뒤로 */
    private Comparator<MarketRowDTO> comparator(String sort, boolean asc) {
        Function<MarketRowDTO, Double> key = switch (sort == null ? "" : sort) {
            case "close" -> r -> toDouble(r.getClose());
            case "changeRate" -> MarketRowDTO::getChangeRate;
            case "per" -> r -> asc && r.getPer() != null && r.getPer() <= 0 ? null : r.getPer();
            case "pbr" -> r -> asc && r.getPbr() != null && r.getPbr() <= 0 ? null : r.getPbr();
            case "roe" -> MarketRowDTO::getRoe;
            case "foreignAmt" -> r -> toDouble(r.getForeignAmt());
            case "pensionAmt" -> r -> toDouble(r.getPensionAmt());
            default -> r -> toDouble(r.getMarketCap());
        };
        Comparator<Double> order = asc ? Comparator.naturalOrder() : Comparator.reverseOrder();
        return Comparator.comparing(key, Comparator.nullsLast(order)).thenComparing(MarketRowDTO::getStockCode);
    }

    private static Double toDouble(Long v) {
        return v == null ? null : v.doubleValue();
    }

    private synchronized List<MarketRowDTO> rows() {
        if (cache != null && System.currentTimeMillis() - loadedAt < CACHE_MILLIS) {
            return cache;
        }
        List<MarketRowDTO> stocks = dartDAO.selectAllStocks();
        LocalDate baseDate = dartDAO.selectSupplyBaseDate();
        if (baseDate != null) {
            fill(stocks, baseDate);
        }
        cache = stocks;
        loadedAt = System.currentTimeMillis();
        return cache;
    }

    private void fill(List<MarketRowDTO> stocks, LocalDate baseDate) {
        Map<String, List<PricePointDTO>> prices = dartDAO
                .selectPriceWindow(dartDAO.selectTradeDateBack(baseDate, SPARK_DAYS), baseDate)
                .stream()
                .collect(Collectors.groupingBy(PricePointDTO::getStockCode));
        Map<String, SupplySummaryDTO> supply = dartDAO
                .selectInvestorAmounts(dartDAO.selectTradeDateBack(baseDate, SUPPLY_DAYS), baseDate)
                .stream()
                .collect(Collectors.toMap(SupplySummaryDTO::getStockCode, Function.identity()));

        // 조건 없는 스크리너 조회 = 전 종목의 PER·PBR·ROE
        Map<String, Object> params = new HashMap<>();
        params.put("searchValue", "");
        Map<String, DartDTO> financials = dartDAO.selectCompaniesWithCondition(params)
                .stream()
                .collect(Collectors.toMap(DartDTO::getStockCode, Function.identity(), (a, b) -> a));

        for (MarketRowDTO row : stocks) {
            row.setBaseDate(baseDate.toString());
            List<PricePointDTO> points = prices.getOrDefault(row.getStockCode(), List.of())
                    .stream()
                    .filter(p -> p.getClosePrice() != null && p.getClosePrice() > 0)
                    .toList();
            row.setSpark(points.stream().map(PricePointDTO::getClosePrice).toList());

            // 기준일 가격이 없는 종목(거래정지 등)은 가격 관련 값을 비움
            int last = points.size() - 1;
            if (last >= 0 && points.get(last).getTradeDate().equals(baseDate)) {
                long close = points.get(last).getClosePrice();
                row.setClose(close);
                if (last > 0) {
                    long prev = points.get(last - 1).getClosePrice();
                    row.setChangeRate((close - prev) * 100.0 / prev);
                }
            }

            SupplySummaryDTO s = supply.get(row.getStockCode());
            if (s != null) {
                row.setForeignAmt(s.getForeignAmt());
                row.setPensionAmt(s.getPensionAmt());
            }

            DartDTO f = financials.get(row.getStockCode());
            if (f == null) {
                continue;
            }
            row.setRoe(f.getRoe());
            Long close = row.getClose();
            if (close == null) {
                continue;
            }
            if (f.getIstcTotqy() != null && f.getIstcTotqy() > 0) {
                row.setMarketCap(close * f.getIstcTotqy());
            }
            // 쿼리의 PER·PBR 은 종목별 최신 종가 기준이므로 기준일 종가로 환산
            if (f.getPriceClose() != null && f.getPriceClose() > 0) {
                double ratio = (double) close / f.getPriceClose();
                row.setPer(f.getPer() == null ? null : f.getPer() * ratio);
                row.setPbr(f.getPbr() == null ? null : f.getPbr() * ratio);
            }
        }
    }
}
