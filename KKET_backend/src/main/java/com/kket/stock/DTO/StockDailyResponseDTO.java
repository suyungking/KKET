package com.kket.stock.DTO;

import java.time.LocalDate;
import java.util.List;

import lombok.Data;

@Data
public class StockDailyResponseDTO {
    private String stockCode;
    private String stockName;
    private String market;
    private String corpCode;
    private LocalDate latestTradeDate;
    private LocalDate startDate;
    private LocalDate endDate;
    private List<StockDailyDetailDTO> rows;
}
