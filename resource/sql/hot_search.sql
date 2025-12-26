CREATE TABLE hot_search (
    trade_date DATE NOT NULL,
    code VARCHAR(10) NOT NULL,
    stock_name VARCHAR(100),
    change_rate VARCHAR(10),
    sector_name VARCHAR(100),
    market_code VARCHAR(10),
    current_price NUMERIC(10, 2),
    market_abbr VARCHAR(10),
    rank_change INT,
    market VARCHAR(10),
    PRIMARY KEY (trade_date, code)
);

CREATE INDEX idx_trade_date_code ON hot_search (trade_date, code);