package com.kket.stock.DTO;

import java.time.LocalDate;

import lombok.Data;

@Data
public class StockDailyDetailDTO {
    private LocalDate tradeDate;
    private String investorType;
    private Long netBuyQty;
    private Long highPrice;
    private Long lowPrice;
    private Long closePrice;
    private Long openPrice;
    private Long volume;
    private Long tradeValue;
}
