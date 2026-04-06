package com.kket.dart.DAO;

import java.util.List;
import java.util.Map;

import org.apache.ibatis.annotations.Mapper;

import com.kket.dart.DTO.CompanyDTO;
import com.kket.dart.DTO.DartDTO;




@Mapper
public interface DartDAO {

    List<DartDTO> selectCompanies(Map<String, Object> params);

    int countCompanies(Map<String, Object> params);

    List<DartDTO> selectCompaniesWithCondition(Map<String, Object> params);

    int countCompaniesWithCondition(Map<String, Object> params);

    List<CompanyDTO> selectDetailsByCorpCode(String corpCode);
}
