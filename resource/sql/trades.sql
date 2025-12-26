CREATE TABLE trades (
    trade_date DATE NOT NULL,
    price_completed BOOLEAN,
    limit_up_completed BOOLEAN,
    hot_search_completed BOOLEAN,
    PRIMARY KEY (trade_date)
);

CREATE INDEX idx_trade_date ON trades (trade_date);