CREATE TABLE stock_data (
    trade_date DATE NOT NULL,
    code VARCHAR(10) NOT NULL,
    name VARCHAR(100),
    change_rate NUMERIC(10, 2),
    latest_price NUMERIC(10, 2),
    turnover_amount NUMERIC(20, 2),
    circulating_market_value NUMERIC(20, 2),
    total_market_value NUMERIC(20, 2),
    turnover_rate NUMERIC(10, 2),
    sealing_funds NUMERIC(20, 2),
    first_sealing_time TIME,
    last_sealing_time TIME,
    breaking_times INT8,
    limit_up_statistics VARCHAR(50),
    consecutive_limit_up INT8,
    industry VARCHAR(100),
    PRIMARY KEY (trade_date, code)
);

CREATE INDEX idx_trade_date_code ON stock_data (trade_date, code);