package com.kket.stock.service;

import java.time.LocalDate;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Service;

import com.kket.page.PageResponseVO;
import com.kket.stock.DAO.StockDAO;
import com.kket.stock.DTO.MarketInvestorFlowResponseDTO;
import com.kket.stock.DTO.MarketInvestorFlowRowDTO;
import com.kket.stock.DTO.PensionTopBuysResponseDTO;
import com.kket.stock.DTO.PensionTopBuyDTO;
import com.kket.stock.DTO.StockDailyResponseDTO;
import com.kket.stock.DTO.StockDTO;
import com.kket.stock.DTO.TradeValueTopDTO;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class Stockservice {
    private final StockDAO stockDAO;

    public PageResponseVO<StockDTO> getDailyStocks(int pageNo, int size, String searchValue) {
        int safePage = Math.max(pageNo, 1);
        int safeSize = Math.max(size, 1);
        int start = (safePage - 1) * safeSize;
        String keyword = (searchValue == null) ? "" : searchValue.trim();

        Map<String, Object> params = new HashMap<>();
        params.put("start", start);
        params.put("size", safeSize);
        params.put("searchValue", keyword);

        int totalCount = stockDAO.countDailyStocks(params);
        var list = stockDAO.selectDailyStocks(params);
        return new PageResponseVO<>(safePage, list, totalCount, safeSize);
    }

    public StockDailyResponseDTO getDailyDetail(String stockCode, LocalDate startDate, LocalDate endDate) {
        StockDTO stockInfo = stockDAO.selectDailyStockInfo(stockCode);
        LocalDate latestTradeDate = stockDAO.selectLatestTradeDate(stockCode);

        StockDailyResponseDTO response = new StockDailyResponseDTO();
        response.setStockCode(stockCode);
        response.setRows(Collections.emptyList());

        if (stockInfo != null) {
            response.setStockName(stockInfo.getStockName());
            response.setMarket(stockInfo.getMarket());
            response.setCorpCode(stockInfo.getCorpCode());
        }

        response.setLatestTradeDate(latestTradeDate);

        if (latestTradeDate == null) {
            return response;
        }

        LocalDate resolvedEndDate = endDate;
        if (resolvedEndDate == null || resolvedEndDate.isAfter(latestTradeDate)) {
            resolvedEndDate = latestTradeDate;
        }

        LocalDate resolvedStartDate = (startDate == null) ? resolvedEndDate.minusMonths(1) : startDate;
        if (resolvedStartDate.isAfter(resolvedEndDate)) {
            resolvedStartDate = resolvedEndDate;
        }

        Map<String, Object> params = new HashMap<>();
        params.put("stockCode", stockCode);
        params.put("startDate", resolvedStartDate);
        params.put("endDate", resolvedEndDate);

        response.setStartDate(resolvedStartDate);
        response.setEndDate(resolvedEndDate);
        response.setRows(stockDAO.selectDailyDetails(params));
        return response;
    }

    /** 시세가 있는 최신 거래일의 거래대금 상위 종목 */
    public List<TradeValueTopDTO> getTradeValueTop(int limit) {
        return stockDAO.selectTradeValueTop(Math.min(Math.max(limit, 1), 50));
    }

    /** 전 종목 합산: 해당 일자 투자자유형별 순매수 중 양(매수)·음(매도) 절대합 */
    public MarketInvestorFlowResponseDTO getMarketInvestorFlow(LocalDate tradeDate) {
        LocalDate date = tradeDate;
        if (date == null) {
            date = stockDAO.selectGlobalLatestTradeDate();
        }
        MarketInvestorFlowResponseDTO out = new MarketInvestorFlowResponseDTO();
        out.setTradeDate(date);
        if (date == null) {
            out.setRows(Collections.emptyList());
            return out;
        }
        List<MarketInvestorFlowRowDTO> rows = stockDAO.selectMarketInvestorFlow(date);
        out.setRows(rows != null ? rows : Collections.emptyList());
        return out;
    }

    /** 투자자유형 연기금등 기준, 해당 일자 순매수 상위 종목 */
    public PensionTopBuysResponseDTO getPensionTopBuys(LocalDate tradeDate, int limit) {
        LocalDate date = tradeDate != null ? tradeDate : stockDAO.selectGlobalLatestTradeDate();
        int cap = Math.min(Math.max(limit, 1), 50);
        PensionTopBuysResponseDTO out = new PensionTopBuysResponseDTO();
        out.setTradeDate(date);
        if (date == null) {
            out.setList(Collections.emptyList());
            return out;
        }
        List<PensionTopBuyDTO> list = stockDAO.selectPensionTopBuys(date, cap);
        out.setList(list != null ? list : Collections.emptyList());
        return out;
    }
}
