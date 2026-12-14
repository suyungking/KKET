package com.kket.dart.DTO;

import lombok.Data;

/** 조건 스크리너의 수급 조건 (쿼리 파라미터 바인딩) */
@Data
public class SupplyCondition {
    /** 쉼표 구분: foreign,inst,pension,person */
    private String supplyInvestors;
    /** 집계 거래일 수: 5 / 20 / 60 */
    private Integer supplyDays;
    /** 최소 순매수 금액(억 원) */
    private Double supplyAmountMin;
    /** 최소 연속 순매수 일수 */
    private Integer supplyStreakMin;
    /** 정렬: foreign / pension */
    private String supplySort;
}
