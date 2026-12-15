package com.kket.stock.DTO;

import lombok.Data;

@Data
public class PensionTopBuyDTO {
    private String stockCode;
    private String stockName;
    private String market;
    private Long netBuyQty;
    /** 순매수 기준일의 종가와 전 거래일 대비 등락률(%) */
    private Long closePrice;
    private Double changeRate;
}
