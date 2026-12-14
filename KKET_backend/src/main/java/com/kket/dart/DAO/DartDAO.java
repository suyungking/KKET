package com.kket.dart.DAO;

import java.time.LocalDate;
import java.util.List;
import java.util.Map;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

import com.kket.dart.DTO.CompanyDTO;
import com.kket.dart.DTO.DartDTO;
import com.kket.dart.DTO.SupplySummaryDTO;




@Mapper
public interface DartDAO {

    List<DartDTO> selectCompanies(Map<String, Object> params);

    int countCompanies(Map<String, Object> params);

    List<DartDTO> selectCompaniesWithCondition(Map<String, Object> params);

    LocalDate selectSupplyBaseDate();

    LocalDate selectTradeDateBack(@Param("baseDate") LocalDate baseDate, @Param("days") int days);

    List<SupplySummaryDTO> selectSupplySummary(@Param("baseDate") LocalDate baseDate,
            @Param("periodStart") LocalDate periodStart, @Param("streakStart") LocalDate streakStart);

    List<CompanyDTO> selectDetailsByCorpCode(String corpCode);
}
