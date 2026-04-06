package com.kket.dart.DTO;

import lombok.Data;

@Data
public class DartDetailDTO {
    private String corpCode;
    private String bsnsYear;
    private String reprtCode;
    private String fsDiv;
    private String stockCode;
    private Long totalAssets;
    private Long totalLiabilities;
    private Long totalEquity;
    private Long revenue;
    private Long operatingIncome;
    private Long netIncomeParent;
    private Long netIncomeTotal;
}

