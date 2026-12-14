package com.kket.dart.DTO;

import lombok.Data;

@Data
public class DartDTO {
    private String stockCode;
    private String stockName;
    private String market;
    private String corpCode;

    /* 아래 값은 조건 스크리너 결과에서만 채워짐 */
    private Double per;
    private Double pbr;
    private Double roe;
    /** 발행주식수, PER·PBR 계산에 쓰인 종가 (종목 목록에서 기준일 가격으로 환산) */
    private Long istcTotqy;
    private Long priceClose;

    /** 수급 집계 기준일 */
    private String supplyBaseDate;
    /** 기간 누적 순매수 추정 금액(원) = 순매수 수량 × 당일 종가 */
    private Long foreignAmt;
    private Long instAmt;
    private Long pensionAmt;
    private Long personAmt;
    /** 기준일까지 연속 순매수 일수 (최대 60) */
    private Integer foreignStreak;
    private Integer instStreak;
    private Integer pensionStreak;
    private Integer personStreak;

}
