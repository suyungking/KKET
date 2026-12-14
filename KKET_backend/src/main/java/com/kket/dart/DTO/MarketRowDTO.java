package com.kket.dart.DTO;

import java.util.List;

import lombok.Data;

/** 재무·수급 종목 목록의 한 줄. 가격은 모두 같은 기준일 */
@Data
public class MarketRowDTO {
    private String stockCode;
    private String stockName;
    private String market;
    private String corpCode;
    private String baseDate;
    private Long close;
    /** 전 거래일 대비 (%) */
    private Double changeRate;
    /** 기준일 종가 × 발행주식수 */
    private Long marketCap;
    private Double per;
    private Double pbr;
    private Double roe;
    /** 최근 5거래일 순매수 추정 금액(원) */
    private Long foreignAmt;
    private Long pensionAmt;
    /** 최근 20거래일 종가 */
    private List<Long> spark;
}
