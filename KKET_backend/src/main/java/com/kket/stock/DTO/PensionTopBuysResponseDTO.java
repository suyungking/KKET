package com.kket.stock.DTO;

import java.time.LocalDate;
import java.util.List;

import lombok.Data;

@Data
public class PensionTopBuysResponseDTO {
    private LocalDate tradeDate;
    private List<PensionTopBuyDTO> list;
}
