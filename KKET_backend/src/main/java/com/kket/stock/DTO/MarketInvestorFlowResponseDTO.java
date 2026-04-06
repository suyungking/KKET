package com.kket.stock.DTO;

import java.time.LocalDate;
import java.util.List;

import lombok.Data;

@Data
public class MarketInvestorFlowResponseDTO {
    private LocalDate tradeDate;
    private List<MarketInvestorFlowRowDTO> rows;
}
