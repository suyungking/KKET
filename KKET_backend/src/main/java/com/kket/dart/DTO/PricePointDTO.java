package com.kket.dart.DTO;

import java.time.LocalDate;

import lombok.Data;

@Data
public class PricePointDTO {
    private String stockCode;
    private LocalDate tradeDate;
    private Long closePrice;
}
