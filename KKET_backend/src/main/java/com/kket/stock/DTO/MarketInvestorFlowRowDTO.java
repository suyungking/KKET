package com.kket.stock.DTO;

import lombok.Data;

@Data
public class MarketInvestorFlowRowDTO {
    private String investorType;
    private Long buyQty;
    private Long sellQty;
}
