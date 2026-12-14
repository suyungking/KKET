package com.kket.dart.DTO;

import lombok.Data;

@Data
public class SupplySummaryDTO {
    private String stockCode;
    private Long foreignAmt;
    private Long instAmt;
    private Long pensionAmt;
    private Long personAmt;
    private Integer foreignStreak;
    private Integer instStreak;
    private Integer pensionStreak;
    private Integer personStreak;
}
