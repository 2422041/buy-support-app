-- 既存のテーブルがあれば削除（作り直し）
DROP TABLE IF EXISTS market_prices;
DROP TABLE IF EXISTS items;
DROP TABLE IF EXISTS markets;
DROP TABLE IF EXISTS areas;

-- 1. 市場マスタ (例: 大田, 豊洲)
CREATE TABLE markets (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) UNIQUE NOT NULL
);

-- 2. 産地マスタ (例: 千葉, 北海道)
CREATE TABLE areas (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) UNIQUE NOT NULL
);

-- 3. 品目マスタ (例: だいこん, まぐろ)
CREATE TABLE items (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    category VARCHAR(20) -- 'vegetable' or 'fish'
);

-- 4. 価格ファクトテーブル (メインのデータ格納場所)
-- 文字列を持たず、IDだけで構成されるため非常に軽量です
CREATE TABLE market_prices (
    id SERIAL PRIMARY KEY,
    market_id INTEGER REFERENCES markets(id),
    item_id INTEGER REFERENCES items(id),
    area_id INTEGER REFERENCES areas(id),
    date DATE NOT NULL,
    price DECIMAL(10, 2), -- kgあたりの価格
    volume DECIMAL(10, 2), -- 数量
    created_at TIMESTAMP DEFAULT NOW(),
    
    -- 同じ市場・日・品目・産地での重複を防ぐ
    UNIQUE(market_id, item_id, area_id, date)
);

-- 検索を高速化するためのインデックス
CREATE INDEX idx_market_prices_date ON market_prices(date);
CREATE INDEX idx_market_prices_item ON market_prices(item_id);