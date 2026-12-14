package com.kket.stock.DTO;

import java.math.BigDecimal;
import java.time.LocalDate;

import lombok.Data;

@Data
public class TradeValueTopDTO {
    private LocalDate tradeDate;
    private String stockCode;
    private String stockName;
    private String market;
    private Long closePrice;
    private Long priceChange;
    private BigDecimal changeRate;
    private Long volume;
    private Long tradeValue;
}
