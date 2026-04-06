package com.kket.stock.DTO;

import java.time.LocalDate;

import lombok.Data;

@Data
public class StockDTO {
    private String stockCode;
    private String stockName;
    private String market;
    private String corpCode;
    private LocalDate latestTradeDate;
}
