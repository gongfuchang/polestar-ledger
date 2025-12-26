CREATE TABLE limit_ups (
    trade_date DATE NOT NULL,
    code VARCHAR(10) NOT NULL,
    name VARCHAR(100),
    change_rate FLOAT8,
    latest_price FLOAT8,
    turnover_amount INT8,
    circulating_market_value FLOAT8,
    total_market_value FLOAT8,
    turnover_rate FLOAT8,
    sealing_funds INT8,
    first_sealing_time TIME,
    last_sealing_time TIME,
    breaking_times INT8,
    limit_up_statistics VARCHAR(50),
    consecutive_limit_up INT8,
    industry VARCHAR(100),
    PRIMARY KEY (trade_date, code)
);

CREATE INDEX idx_trade_date_code ON stock_data (trade_date, code);