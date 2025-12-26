CREATE TABLE strong_pool (
    trade_date DATE NOT NULL,
    code VARCHAR(10) NOT NULL,
    name VARCHAR(100),
    change_rate FLOAT8,
    latest_price FLOAT8,
    limit_up_price FLOAT8,
    turnover_amount INT8,
    circulating_market_value FLOAT8,
    total_market_value FLOAT8,
    turnover_rate FLOAT8,
    speed_up FLOAT8,
    is_new_high INT8,
    volume_ratio FLOAT8,
    limit_up_statistics VARCHAR(50),
    selection_reason VARCHAR(100),
    industry VARCHAR(100),
    PRIMARY KEY (trade_date, code)
);

CREATE INDEX idx_trade_date_code ON strong_pool (trade_date, code);