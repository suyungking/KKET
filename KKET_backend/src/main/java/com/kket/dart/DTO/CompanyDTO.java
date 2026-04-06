package com.kket.dart.DTO;

import lombok.Data;

@Data
public class CompanyDTO {
	private String corpCode;
	private String bsnsYear;
	private String reprtCode;
	private String fsDiv;
	private String stockCode;
	private String stockName;
	/** TB_STOCK.market (코스피·코스닥 등) */
	private String market;
	private Long totalAssets;
	private Long totalLiabilities;
	private Long totalEquity;
	private Long revenue;
	private Long operatingIncome;
	/** 지배기업 순이익(분기/반기/당기) */
	private Long netIncomeParent;
	/** 전체 순이익(분기/반기/당기) */
	private Long netIncomeTotal;
	/** 발행주식 총수 (TB_DART_SUMMARY) */
	private Long istcTotqy;
	/** TB_TRADE_PRICE 기준 최근 거래일 종가 (종목당 동일 값 반복) */
	private Long latestClosePrice;
}

