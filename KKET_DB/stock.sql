CREATE TABLE `TB_STOCK` (
  `stock_code` char(6) NOT NULL COMMENT '종목코드(6자리)',
  `stock_name` varchar(50) NOT NULL COMMENT '종목명',
  `market` varchar(50) NOT NULL COMMENT '상장시장구분(KOSPI/KOSDAQ/KONEX 등)',
  `corp_code` char(8) DEFAULT NULL,
  PRIMARY KEY (`stock_code`)
);

CREATE TABLE `TB_TRADE_DAILY` (
  `stock_code` char(6) NOT NULL COMMENT '종목코드(6자리)',
  `trade_date` date NOT NULL COMMENT '거래일',
  `investor_type` varchar(50) NOT NULL COMMENT '투자자유형(외국인/개인/기관계/증권/...)',
  `net_buy_qty` bigint(20) NOT NULL COMMENT '순매수수량(+매수, -매도)',
  PRIMARY KEY (`stock_code`,`trade_date`,`investor_type`),
  KEY `idx_trade_date` (`trade_date`),
  KEY `idx_investor_date_stock` (`investor_type`,`trade_date`,`stock_code`),
  CONSTRAINT `fk_trade_daily_stock` FOREIGN KEY (`stock_code`) REFERENCES `TB_STOCK` (`stock_code`) ON UPDATE CASCADE
);

-- 종목·일자별 시세(고/저/종)만 저장 (수급 TB_TRADE_DAILY와 분리)
CREATE TABLE `TB_TRADE_PRICE` (
  `stock_code` char(6) NOT NULL COMMENT '종목코드(6자리)',
  `trade_date` date NOT NULL COMMENT '거래일',
  `high_price` bigint(20) DEFAULT NULL COMMENT '당일 최고가',
  `low_price` bigint(20) DEFAULT NULL COMMENT '당일 최저가',
  `close_price` bigint(20) DEFAULT NULL COMMENT '당일 종가',
  `open_price` bigint(20) DEFAULT NULL COMMENT '당일 시가',
  `volume` bigint(20) DEFAULT NULL COMMENT '누적 거래량(주)',
  `trade_value` bigint(20) DEFAULT NULL COMMENT '누적 거래대금(원)',
  `price_change` bigint(20) DEFAULT NULL COMMENT '전일대비(원)',
  `change_rate` decimal(10,2) DEFAULT NULL COMMENT '등락률(%)',
  PRIMARY KEY (`stock_code`,`trade_date`),
  KEY `idx_trade_price_date` (`trade_date`),
  CONSTRAINT `fk_trade_price_stock` FOREIGN KEY (`stock_code`) REFERENCES `TB_STOCK` (`stock_code`) ON UPDATE CASCADE
);

CREATE TABLE `TB_DART_SUMMARY` (
  `corp_code` char(8) NOT NULL,
  `bsns_year` char(4) NOT NULL,
  `reprt_code` char(5) NOT NULL,
  `fs_div` char(3) NOT NULL,
  `stock_code` char(6) NOT NULL,
  `total_assets` bigint(20) DEFAULT NULL,
  `total_liabilities` bigint(20) DEFAULT NULL,
  `total_equity` bigint(20) DEFAULT NULL,
  `revenue` bigint(20) DEFAULT NULL COMMENT '매출액(일반) 또는 영업수익(금융·보험 등 업종별 상위 매출)',
  `operating_income` bigint(20) DEFAULT NULL,
  `net_income_parent` BIGINT NULL,
  `net_income_total` BIGINT NULL,
  `istc_totqy` bigint(20) DEFAULT NULL COMMENT '발행주식의 총수',
  PRIMARY KEY (`corp_code`,`bsns_year`,`reprt_code`,`fs_div`),
  KEY `idx_fs_year` (`bsns_year`),
  KEY `idx_fs_stock_code` (`stock_code`),
  CONSTRAINT `fk_fs_stock` FOREIGN KEY (`stock_code`) REFERENCES `TB_STOCK` (`stock_code`) ON UPDATE CASCADE
);


