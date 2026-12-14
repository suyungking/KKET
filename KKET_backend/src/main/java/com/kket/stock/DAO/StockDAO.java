package com.kket.stock.DAO;

import java.time.LocalDate;
import java.util.List;
import java.util.Map;

import org.apache.ibatis.annotations.Mapper;

import org.apache.ibatis.annotations.Param;

import com.kket.stock.DTO.MarketInvestorFlowRowDTO;
import com.kket.stock.DTO.PensionTopBuyDTO;
import com.kket.stock.DTO.StockDTO;
import com.kket.stock.DTO.StockDailyDetailDTO;
import com.kket.stock.DTO.TradeValueTopDTO;

@Mapper
public interface StockDAO {
    List<StockDTO> selectDailyStocks(Map<String, Object> params);

    int countDailyStocks(Map<String, Object> params);

    StockDTO selectDailyStockInfo(String stockCode);

    LocalDate selectLatestTradeDate(String stockCode);

    List<StockDailyDetailDTO> selectDailyDetails(Map<String, Object> params);

    LocalDate selectGlobalLatestTradeDate();

    List<TradeValueTopDTO> selectTradeValueTop(@Param("limit") int limit);

    List<MarketInvestorFlowRowDTO> selectMarketInvestorFlow(@Param("tradeDate") LocalDate tradeDate);

    List<PensionTopBuyDTO> selectPensionTopBuys(@Param("tradeDate") LocalDate tradeDate, @Param("limit") int limit);
}
