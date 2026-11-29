PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_meta (
    meta_key TEXT PRIMARY KEY,
    meta_value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (
        role IN ('CUSTOMER', 'HOTEL_STAFF', 'PLATFORM_ADMIN')
    ),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS hotels (
    hotel_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    address TEXT NOT NULL,
    phone TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'SUSPENDED', 'CLOSED')),
    check_in_time TEXT NOT NULL,
    check_out_time TEXT NOT NULL,
    check_in_out_rules TEXT NOT NULL,
    suspended_reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS hotel_staff (
    user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE RESTRICT,
    hotel_id TEXT NOT NULL REFERENCES hotels(hotel_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS room_types (
    room_type_id TEXT PRIMARY KEY,
    hotel_id TEXT NOT NULL REFERENCES hotels(hotel_id) ON DELETE RESTRICT,
    name TEXT NOT NULL,
    bed_type TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    facilities_json TEXT NOT NULL DEFAULT '[]',
    images_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'INACTIVE')),
    UNIQUE (hotel_id, name)
);

CREATE TABLE IF NOT EXISTS daily_inventory (
    room_type_id TEXT NOT NULL REFERENCES room_types(room_type_id)
        ON DELETE RESTRICT,
    business_date TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    blocked INTEGER NOT NULL DEFAULT 0 CHECK (blocked >= 0),
    reserved INTEGER NOT NULL DEFAULT 0 CHECK (reserved >= 0),
    occupied INTEGER NOT NULL DEFAULT 0 CHECK (occupied >= 0),
    PRIMARY KEY (room_type_id, business_date),
    CHECK (blocked + reserved + occupied <= capacity)
);

CREATE TABLE IF NOT EXISTS daily_prices (
    room_type_id TEXT NOT NULL REFERENCES room_types(room_type_id)
        ON DELETE RESTRICT,
    business_date TEXT NOT NULL,
    amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
    currency TEXT NOT NULL DEFAULT 'CNY' CHECK (length(currency) = 3),
    PRIMARY KEY (room_type_id, business_date)
);

CREATE TABLE IF NOT EXISTS hotel_closures (
    closure_id TEXT PRIMARY KEY,
    hotel_id TEXT NOT NULL REFERENCES hotels(hotel_id) ON DELETE RESTRICT,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_by TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    created_at TEXT NOT NULL,
    CHECK (end_date > start_date)
);

CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    order_no TEXT NOT NULL UNIQUE,
    request_id TEXT NOT NULL,
    customer_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    hotel_id TEXT NOT NULL REFERENCES hotels(hotel_id) ON DELETE RESTRICT,
    room_type_id TEXT NOT NULL REFERENCES room_types(room_type_id)
        ON DELETE RESTRICT,
    room_count INTEGER NOT NULL CHECK (room_count > 0),
    check_in TEXT NOT NULL,
    check_out TEXT NOT NULL,
    contact_name TEXT NOT NULL,
    contact_phone TEXT NOT NULL,
    total_amount_cents INTEGER NOT NULL CHECK (total_amount_cents >= 0),
    currency TEXT NOT NULL DEFAULT 'CNY' CHECK (length(currency) = 3),
    status TEXT NOT NULL CHECK (
        status IN (
            'PENDING',
            'CONFIRMED',
            'CHECKED_IN',
            'COMPLETED',
            'CANCELLED',
            'REJECTED',
            'EXPIRED'
        )
    ),
    created_at TEXT NOT NULL,
    expires_at TEXT,
    actual_check_in_at TEXT,
    actual_check_out_at TEXT,
    last_status_reason TEXT NOT NULL DEFAULT '',
    UNIQUE (customer_id, request_id),
    CHECK (check_out > check_in)
);

CREATE TABLE IF NOT EXISTS order_nights (
    order_id TEXT NOT NULL REFERENCES orders(order_id) ON DELETE RESTRICT,
    business_date TEXT NOT NULL,
    unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents >= 0),
    currency TEXT NOT NULL DEFAULT 'CNY' CHECK (length(currency) = 3),
    PRIMARY KEY (order_id, business_date)
);

CREATE TABLE IF NOT EXISTS change_requests (
    change_request_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(order_id) ON DELETE RESTRICT,
    request_id TEXT NOT NULL,
    new_room_type_id TEXT NOT NULL REFERENCES room_types(room_type_id)
        ON DELETE RESTRICT,
    new_check_in TEXT NOT NULL,
    new_check_out TEXT NOT NULL,
    new_room_count INTEGER NOT NULL CHECK (new_room_count > 0),
    quoted_amount_cents INTEGER NOT NULL CHECK (quoted_amount_cents >= 0),
    currency TEXT NOT NULL DEFAULT 'CNY' CHECK (length(currency) = 3),
    status TEXT NOT NULL CHECK (
        status IN ('PENDING', 'APPROVED', 'REJECTED', 'EXPIRED')
    ),
    created_at TEXT NOT NULL,
    expires_at TEXT,
    processed_at TEXT,
    processed_by TEXT REFERENCES users(user_id) ON DELETE RESTRICT,
    reason TEXT NOT NULL DEFAULT '',
    UNIQUE (order_id, request_id),
    CHECK (new_check_out > new_check_in)
);

CREATE TABLE IF NOT EXISTS change_request_nights (
    change_request_id TEXT NOT NULL
        REFERENCES change_requests(change_request_id) ON DELETE RESTRICT,
    business_date TEXT NOT NULL,
    unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents >= 0),
    currency TEXT NOT NULL DEFAULT 'CNY' CHECK (length(currency) = 3),
    PRIMARY KEY (change_request_id, business_date)
);

CREATE TABLE IF NOT EXISTS operation_logs (
    operation_id TEXT PRIMARY KEY,
    actor_user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    hotel_id TEXT REFERENCES hotels(hotel_id) ON DELETE RESTRICT,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    result TEXT NOT NULL CHECK (result IN ('SUCCESS', 'REJECTED', 'FAILED')),
    before_status TEXT,
    after_status TEXT,
    reason TEXT NOT NULL DEFAULT '',
    request_id TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_exceptions (
    exception_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(order_id) ON DELETE RESTRICT,
    hotel_id TEXT NOT NULL REFERENCES hotels(hotel_id) ON DELETE RESTRICT,
    handled_by TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    reason TEXT NOT NULL,
    contact_note TEXT NOT NULL,
    resolution TEXT NOT NULL CHECK (
        resolution IN (
            'CONTACT_PENDING',
            'CUSTOMER_AGREED_CANCEL',
            'CUSTOMER_KEPT_BOOKING'
        )
    ),
    created_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_change_requests_one_pending
ON change_requests(order_id)
WHERE status = 'PENDING';

CREATE INDEX IF NOT EXISTS ix_hotels_city_status
ON hotels(city, status);

CREATE INDEX IF NOT EXISTS ix_orders_customer_status
ON orders(customer_id, status);

CREATE INDEX IF NOT EXISTS ix_orders_hotel_status
ON orders(hotel_id, status);

CREATE INDEX IF NOT EXISTS ix_orders_check_in
ON orders(check_in);

CREATE INDEX IF NOT EXISTS ix_operation_logs_order_time
ON operation_logs(target_id, created_at);

CREATE INDEX IF NOT EXISTS ix_hotel_closures_period
ON hotel_closures(hotel_id, start_date, end_date);

CREATE INDEX IF NOT EXISTS ix_order_exceptions_order
ON order_exceptions(order_id, created_at);

CREATE TRIGGER IF NOT EXISTS operation_logs_no_update
BEFORE UPDATE ON operation_logs
BEGIN
    SELECT RAISE(ABORT, 'operation_logs are append-only');
END;

CREATE TRIGGER IF NOT EXISTS operation_logs_no_delete
BEFORE DELETE ON operation_logs
BEGIN
    SELECT RAISE(ABORT, 'operation_logs are append-only');
END;

INSERT INTO schema_meta(meta_key, meta_value)
VALUES ('schema_version', '2')
ON CONFLICT(meta_key) DO UPDATE SET meta_value = excluded.meta_value;

