package com.kket.stock.DTO;

import lombok.Data;

@Data
public class PensionTopBuyDTO {
    private String stockCode;
    private String stockName;
    private String market;
    private Long netBuyQty;
}
