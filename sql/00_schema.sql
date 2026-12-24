-- =====================================================================
-- 00_schema.sql  |  Create the database, tables, indexes, and load data
-- Run from the repository root (so the relative CSV paths resolve):
--   mysql --local-infile=1 -u root -p < sql/00_schema.sql
-- Prerequisites: python python/01_data_cleaning.py  (creates data/processed/*.csv)
--                SET GLOBAL local_infile = 1;        (once, as admin: MySQL 8 has it off by default)
-- MySQL 8.0+ (also tested on MariaDB 10.11)
-- =====================================================================

CREATE DATABASE IF NOT EXISTS digital_payments;
USE digital_payments;

DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS merchants;

-- Dimension: one row per customer
CREATE TABLE customers (
    customer_id          VARCHAR(10)  PRIMARY KEY,
    signup_date          DATE         NOT NULL,
    acquisition_channel  VARCHAR(30)  NOT NULL,
    age_group            VARCHAR(10)  NOT NULL,
    kyc_status           VARCHAR(10)  NOT NULL,
    city                 VARCHAR(40)  NOT NULL,
    primary_device       VARCHAR(10)  NOT NULL,
    state                VARCHAR(40)  NOT NULL,
    city_tier            VARCHAR(10)  NOT NULL
);

-- Dimension: one row per merchant
CREATE TABLE merchants (
    merchant_id          VARCHAR(10)   PRIMARY KEY,
    merchant_category    VARCHAR(40)   NOT NULL,
    merchant_fee_rate    DECIMAL(6,4)  NOT NULL   -- assumed fee; UPI P2M MDR is zero in India
);

-- Fact: one row per payment attempt (success or failure)
CREATE TABLE transactions (
    transaction_id        VARCHAR(12)    PRIMARY KEY,
    customer_id           VARCHAR(10)    NOT NULL,
    merchant_id           VARCHAR(10)    NOT NULL,
    transaction_datetime  DATETIME       NOT NULL,
    transaction_date      DATE           NOT NULL,
    txn_month             CHAR(7)        NOT NULL,
    txn_hour              TINYINT        NOT NULL,
    weekday               CHAR(3)        NOT NULL,
    amount                DECIMAL(12,2)  NOT NULL,
    merchant_category     VARCHAR(40)    NOT NULL,
    city                  VARCHAR(40)    NOT NULL,
    state                 VARCHAR(40)    NOT NULL,
    payment_method        VARCHAR(10)    NOT NULL,
    device_type           VARCHAR(10)    NOT NULL,
    upi_bank              VARCHAR(10)    NULL,
    transaction_status    VARCHAR(10)    NOT NULL,
    failure_reason        VARCHAR(40)    NULL,
    is_success            TINYINT        NOT NULL,
    customer_type         VARCHAR(10)    NOT NULL,   -- New = customer's first active month
    cashback              DECIMAL(10,2)  NOT NULL,
    merchant_fee          DECIMAL(12,2)  NOT NULL,
    is_amount_outlier     TINYINT        NOT NULL,
    CONSTRAINT fk_tx_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    CONSTRAINT fk_tx_merchant FOREIGN KEY (merchant_id) REFERENCES merchants (merchant_id),
    INDEX ix_tx_date (transaction_date),
    INDEX ix_tx_month (txn_month),
    INDEX ix_tx_customer_date (customer_id, transaction_date),
    INDEX ix_tx_status (transaction_status)
);

-- ---------- Load data ----------
LOAD DATA LOCAL INFILE 'data/processed/customers_clean.csv'
INTO TABLE customers
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'data/processed/merchants_clean.csv'
INTO TABLE merchants
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'data/processed/transactions_clean.csv'
INTO TABLE transactions
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(transaction_id, customer_id, merchant_id, transaction_datetime, transaction_date, txn_month,
 txn_hour, weekday, amount, merchant_category, city, state, payment_method, device_type,
 @upi_bank, transaction_status, @failure_reason, is_success, customer_type, cashback,
 merchant_fee, is_amount_outlier)
SET upi_bank       = NULLIF(@upi_bank, ''),
    failure_reason = NULLIF(@failure_reason, '');

-- ---------- Sanity checks ----------
SELECT 'customers' AS table_name, COUNT(*) AS row_count FROM customers
UNION ALL SELECT 'merchants', COUNT(*) FROM merchants
UNION ALL SELECT 'transactions', COUNT(*) FROM transactions;
