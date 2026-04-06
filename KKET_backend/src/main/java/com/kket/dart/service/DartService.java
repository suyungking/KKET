package com.kket.dart.service;

import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Service;

import com.kket.dart.DAO.DartDAO;
import com.kket.dart.DTO.CompanyDTO;
import com.kket.dart.DTO.DartDTO;
import com.kket.page.PageResponseVO;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class DartService {
    private final DartDAO dartDAO;

    public PageResponseVO<DartDTO> getCompanies(int pageNo, int size, String searchValue,
            Double perMin, Double perMax, Double pbrMin, Double pbrMax,
            Double roeMin, Double roeMax, Double debtRatioMin, Double debtRatioMax,
            Double revenueGrowthMin, Double revenueGrowthMax,
            Double netIncomeGrowthMin, Double netIncomeGrowthMax) {
        int safePage = Math.max(pageNo, 1);
        int safeSize = Math.max(size, 1);
        int start = (safePage - 1) * safeSize;
        String keyword = (searchValue == null) ? "" : searchValue.trim();

        Map<String, Object> params = new HashMap<>();
        params.put("start", start);
        params.put("size", safeSize);
        params.put("searchValue", keyword);
        params.put("perMin", perMin);
        params.put("perMax", perMax);
        params.put("pbrMin", pbrMin);
        params.put("pbrMax", pbrMax);
        params.put("roeMin", roeMin);
        params.put("roeMax", roeMax);
        params.put("debtRatioMin", debtRatioMin);
        params.put("debtRatioMax", debtRatioMax);
        params.put("revenueGrowthMin", revenueGrowthMin);
        params.put("revenueGrowthMax", revenueGrowthMax);
        params.put("netIncomeGrowthMin", netIncomeGrowthMin);
        params.put("netIncomeGrowthMax", netIncomeGrowthMax);

        boolean useCondition = (perMin != null || perMax != null || pbrMin != null || pbrMax != null
                || roeMin != null || roeMax != null || debtRatioMin != null || debtRatioMax != null
                || revenueGrowthMin != null || revenueGrowthMax != null
                || netIncomeGrowthMin != null || netIncomeGrowthMax != null);

        int totalCount;
        List<DartDTO> list;
        if (useCondition) {
            totalCount = dartDAO.countCompaniesWithCondition(params);
            list = dartDAO.selectCompaniesWithCondition(params);
        } else {
            totalCount = dartDAO.countCompanies(params);
            list = dartDAO.selectCompanies(params);
        }
        return new PageResponseVO<>(safePage, list, totalCount, safeSize);
    }

    public List<CompanyDTO> getDetailsByCorpCode(String corpCode) {
        List<CompanyDTO> rows = dartDAO.selectDetailsByCorpCode(corpCode);
        return rows != null ? rows : Collections.emptyList();
    }
}
