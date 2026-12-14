package com.kket.stock.controller;

import java.time.LocalDate;
import java.util.List;

import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.kket.page.PageResponseVO;
import com.kket.stock.DTO.MarketInvestorFlowResponseDTO;
import com.kket.stock.DTO.PensionTopBuysResponseDTO;
import com.kket.stock.DTO.StockDTO;
import com.kket.stock.DTO.StockDailyResponseDTO;
import com.kket.stock.DTO.TradeValueTopDTO;
import com.kket.stock.service.Stockservice;

import lombok.RequiredArgsConstructor;

@RestController
@RequestMapping("stock")
@RequiredArgsConstructor
public class StockController {
    private final Stockservice stockservice;

    @GetMapping("/daily/stocks")
    public ResponseEntity<PageResponseVO<StockDTO>> dailyStocks(
        @RequestParam(name = "page", defaultValue = "1") int page,
        @RequestParam(name = "size", defaultValue = "10") int size,
        @RequestParam(name = "searchValue", defaultValue = "") String searchValue
    ) {
        return ResponseEntity.ok(stockservice.getDailyStocks(page, size, searchValue));
    }

    @GetMapping("/daily/detail")
    public ResponseEntity<StockDailyResponseDTO> dailyDetail(
        @RequestParam(name = "stockCode") String stockCode,
        @RequestParam(name = "startDate", required = false)
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate startDate,
        @RequestParam(name = "endDate", required = false)
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate endDate
    ) {
        return ResponseEntity.ok(stockservice.getDailyDetail(stockCode, startDate, endDate));
    }

    @GetMapping("/daily/trade-value-top")
    public ResponseEntity<List<TradeValueTopDTO>> tradeValueTop(
        @RequestParam(name = "limit", defaultValue = "10") int limit
    ) {
        return ResponseEntity.ok(stockservice.getTradeValueTop(limit));
    }

    @GetMapping("/daily/market-flow")
    public ResponseEntity<MarketInvestorFlowResponseDTO> marketFlow(
        @RequestParam(name = "tradeDate", required = false)
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate tradeDate
    ) {
        return ResponseEntity.ok(stockservice.getMarketInvestorFlow(tradeDate));
    }

    @GetMapping("/daily/pension-top-buys")
    public ResponseEntity<PensionTopBuysResponseDTO> pensionTopBuys(
        @RequestParam(name = "tradeDate", required = false)
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate tradeDate,
        @RequestParam(name = "limit", defaultValue = "5") int limit
    ) {
        return ResponseEntity.ok(stockservice.getPensionTopBuys(tradeDate, limit));
    }
}
