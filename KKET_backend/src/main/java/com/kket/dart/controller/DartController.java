package com.kket.dart.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

import com.kket.dart.DTO.CompanyDTO;
import com.kket.dart.DTO.DartDTO;
import com.kket.dart.DTO.MarketRowDTO;
import com.kket.dart.DTO.SupplyCondition;
import com.kket.dart.service.DartService;
import com.kket.dart.service.MarketListService;
import com.kket.page.PageResponseVO;

import lombok.RequiredArgsConstructor;

@RestController
@RequestMapping("dart")
@RequiredArgsConstructor
public class DartController {
    private final DartService dartService;
    private final MarketListService marketListService;

    @GetMapping("/market-list")
    public ResponseEntity<PageResponseVO<MarketRowDTO>> marketList(
        @RequestParam(name = "type", defaultValue = "fin") String type,
        @RequestParam(name = "page", defaultValue = "1") int page,
        @RequestParam(name = "size", defaultValue = "10") int size,
        @RequestParam(name = "searchValue", defaultValue = "") String searchValue,
        @RequestParam(name = "sort", defaultValue = "marketCap") String sort,
        @RequestParam(name = "dir", defaultValue = "desc") String dir
    ) {
        return ResponseEntity.ok(marketListService.getList(type, page, size, searchValue, sort, dir));
    }

    @GetMapping("/companies")
    public ResponseEntity<PageResponseVO<DartDTO>> companies(
        @RequestParam(name = "page", defaultValue = "1") int page,
        @RequestParam(name = "size", defaultValue = "10") int size,
        @RequestParam(name = "searchValue", defaultValue = "") String searchValue,
        @RequestParam(name = "perMin", required = false) Double perMin,
        @RequestParam(name = "perMax", required = false) Double perMax,
        @RequestParam(name = "pbrMin", required = false) Double pbrMin,
        @RequestParam(name = "pbrMax", required = false) Double pbrMax,
        @RequestParam(name = "roeMin", required = false) Double roeMin,
        @RequestParam(name = "roeMax", required = false) Double roeMax,
        @RequestParam(name = "debtRatioMin", required = false) Double debtRatioMin,
        @RequestParam(name = "debtRatioMax", required = false) Double debtRatioMax,
        @RequestParam(name = "revenueGrowthMin", required = false) Double revenueGrowthMin,
        @RequestParam(name = "revenueGrowthMax", required = false) Double revenueGrowthMax,
        @RequestParam(name = "netIncomeGrowthMin", required = false) Double netIncomeGrowthMin,
        @RequestParam(name = "netIncomeGrowthMax", required = false) Double netIncomeGrowthMax,
        SupplyCondition supply
    ) {
        return ResponseEntity.ok(dartService.getCompanies(page, size, searchValue,
            perMin, perMax, pbrMin, pbrMax, roeMin, roeMax,
            debtRatioMin, debtRatioMax, revenueGrowthMin, revenueGrowthMax,
            netIncomeGrowthMin, netIncomeGrowthMax, supply));
    }

    /**
     * 기업별 DART 요약 행 목록 (프론트에서 PER/EPS 등 KPI 산출).
     * 과거 호환 및 직렬화 안정성을 위해 배열만 반환합니다.
     */
    @GetMapping("/detail")
    public ResponseEntity<List<CompanyDTO>> detail(
        @RequestParam(name = "corpCode") String corpCode) {
        return ResponseEntity.ok(dartService.getDetailsByCorpCode(corpCode));
    }
}
