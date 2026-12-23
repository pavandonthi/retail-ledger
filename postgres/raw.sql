CREATE TABLE IF NOT EXISTS raw.deliveries (
    delivery_date date PRIMARY KEY,
    batch_version integer NOT NULL,
    replay_sequence integer NOT NULL,
    simulated_received_at timestamptz NOT NULL,
    payload_sha256 text,
    row_count integer NOT NULL CHECK (row_count >= 0),
    signed_gbp numeric NOT NULL
);

CREATE TABLE IF NOT EXISTS raw.invoice_lines (
    workbook_sha256 text NOT NULL,
    sheet_name text NOT NULL,
    excel_row integer NOT NULL CHECK (excel_row >= 2),
    invoice text NOT NULL,
    stock_code text NOT NULL,
    description text,
    quantity integer NOT NULL,
    invoice_date timestamp NOT NULL,
    price numeric NOT NULL,
    customer_id text,
    country text NOT NULL,
    delivery_date date GENERATED ALWAYS AS (invoice_date::date) STORED
        REFERENCES raw.deliveries (delivery_date),
    PRIMARY KEY (workbook_sha256, sheet_name, excel_row)
);

CREATE INDEX IF NOT EXISTS invoice_lines_delivery_date_idx
    ON raw.invoice_lines (delivery_date);

CREATE TABLE IF NOT EXISTS raw.delivery_attempts (
    attempt_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    delivery_date date NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    outcome text NOT NULL CHECK (outcome IN ('loaded', 'skipped', 'conflict', 'failed')),
    error_type text
);
