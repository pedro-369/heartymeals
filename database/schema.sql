-- HeartyFlow SQLite schema
-- Run via database.connection.init_db()
--
-- Tables: recipes, ingredients, recipe_ingredients, menus, menu_items,
--         inventory, suppliers, customers, orders, order_items, feedback

PRAGMA foreign_keys = ON;

-- =============================================================================
-- SUPPLIERS
-- =============================================================================

CREATE TABLE IF NOT EXISTS suppliers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL UNIQUE,
    contact_name    TEXT,
    email           TEXT,
    phone           TEXT,
    website         TEXT,
    lead_time_days  INTEGER NOT NULL DEFAULT 7,
    min_order_value REAL,
    payment_terms   TEXT,
    is_active       INTEGER NOT NULL DEFAULT 1,
    notes           TEXT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

-- =============================================================================
-- INGREDIENTS
-- =============================================================================

CREATE TABLE IF NOT EXISTS ingredients (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    name                TEXT NOT NULL,
    name_pt             TEXT,
    category            TEXT,
    default_unit        TEXT NOT NULL DEFAULT 'g',
    -- Costing: purchase price per purchase_unit, adjusted by yield/waste
    purchase_unit       TEXT NOT NULL DEFAULT 'kg',
    cost_per_purchase   REAL NOT NULL DEFAULT 0.0,
    preferred_supplier_id INTEGER REFERENCES suppliers(id) ON DELETE SET NULL,
    yield_pct           REAL NOT NULL DEFAULT 100.0,
    waste_pct           REAL NOT NULL DEFAULT 0.0,
    allergens           TEXT,
    is_active           INTEGER NOT NULL DEFAULT 1,
    notes               TEXT,
    created_at          TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at          TEXT NOT NULL DEFAULT (datetime('now'))
);

-- =============================================================================
-- RECIPES
-- =============================================================================

CREATE TABLE IF NOT EXISTS recipes (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    name                    TEXT NOT NULL,
    name_pt                 TEXT,
    category                TEXT,
    description             TEXT,
    yield_portions          REAL NOT NULL DEFAULT 1,
    yield_grams             REAL,
    portion_size_g          REAL,
    calories_per_portion    REAL,
    suggested_sell_price    REAL,
    prep_minutes            INTEGER,
    cook_minutes            INTEGER,
    -- Per-portion overhead (added on top of ingredient roll-up)
    packaging_cost          REAL NOT NULL DEFAULT 0.0,
    labour_cost             REAL NOT NULL DEFAULT 0.0,
    overhead_cost           REAL NOT NULL DEFAULT 0.0,
    target_food_cost_pct    REAL,
    -- Cached costing (refreshed by app; NULL until calculated)
    cached_ingredient_cost  REAL,
    cached_total_cost       REAL,
    cached_cost_per_portion REAL,
    cost_updated_at         TEXT,
    instructions            TEXT,
    is_active               INTEGER NOT NULL DEFAULT 1,
    notes                   TEXT,
    created_at              TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at              TEXT NOT NULL DEFAULT (datetime('now'))
);

-- =============================================================================
-- RECIPE_INGREDIENTS (many-to-many with quantities)
-- =============================================================================

CREATE TABLE IF NOT EXISTS recipe_ingredients (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    recipe_id       INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    ingredient_id   INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE RESTRICT,
    quantity        REAL NOT NULL CHECK (quantity > 0),
    unit            TEXT NOT NULL,
    -- Optional per-line overrides for costing accuracy
    yield_pct       REAL,
    waste_pct       REAL,
    cost_override   REAL,
    sort_order      INTEGER NOT NULL DEFAULT 0,
    notes           TEXT,
    UNIQUE (recipe_id, ingredient_id)
);

-- =============================================================================
-- MENUS (weekly / seasonal menu cycles)
-- =============================================================================

CREATE TABLE IF NOT EXISTS menus (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    name_pt         TEXT,
    week_start      TEXT NOT NULL,
    week_end        TEXT,
    status          TEXT NOT NULL DEFAULT 'draft'
                        CHECK (status IN ('draft', 'published', 'closed')),
    order_deadline  TEXT,
    notes           TEXT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

-- =============================================================================
-- MENU_ITEMS (recipes offered on a menu with sell price & margin snapshot)
-- =============================================================================

CREATE TABLE IF NOT EXISTS menu_items (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    menu_id                 INTEGER NOT NULL REFERENCES menus(id) ON DELETE CASCADE,
    recipe_id               INTEGER NOT NULL REFERENCES recipes(id) ON DELETE RESTRICT,
    name                    TEXT NOT NULL,
    name_pt                 TEXT,
    sell_price              REAL NOT NULL CHECK (sell_price >= 0),
    -- Profitability snapshot (populated when menu is published)
    food_cost               REAL,
    total_cost              REAL,
    gross_margin            REAL,
    margin_pct              REAL,
    food_cost_pct           REAL,
    sort_order              INTEGER NOT NULL DEFAULT 0,
    is_featured             INTEGER NOT NULL DEFAULT 0,
    is_active               INTEGER NOT NULL DEFAULT 1,
    created_at              TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at              TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (menu_id, recipe_id)
);

-- =============================================================================
-- INVENTORY
-- =============================================================================

CREATE TABLE IF NOT EXISTS inventory (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ingredient_id   INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    supplier_id     INTEGER REFERENCES suppliers(id) ON DELETE SET NULL,
    quantity_on_hand REAL NOT NULL DEFAULT 0 CHECK (quantity_on_hand >= 0),
    unit            TEXT NOT NULL,
    reorder_point   REAL NOT NULL DEFAULT 0,
    reorder_qty     REAL NOT NULL DEFAULT 0,
    unit_cost       REAL NOT NULL DEFAULT 0.0,
    expiry_date     TEXT,
    lot_number      TEXT,
    location        TEXT,
    last_received   TEXT,
    last_counted_at TEXT,
    notes           TEXT,
    updated_at      TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (ingredient_id, lot_number)
);

-- =============================================================================
-- CUSTOMERS
-- =============================================================================

CREATE TABLE IF NOT EXISTS customers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    email           TEXT UNIQUE,
    phone           TEXT,
    locale          TEXT NOT NULL DEFAULT 'en' CHECK (locale IN ('en', 'pt')),
    dietary_notes   TEXT,
    referral_source TEXT,
    is_active       INTEGER NOT NULL DEFAULT 1,
    notes           TEXT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

-- =============================================================================
-- ORDERS
-- =============================================================================

CREATE TABLE IF NOT EXISTS orders (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id     INTEGER REFERENCES customers(id) ON DELETE SET NULL,
    menu_id         INTEGER REFERENCES menus(id) ON DELETE SET NULL,
    order_date      TEXT NOT NULL DEFAULT (date('now')),
    delivery_date   TEXT,
    status          TEXT NOT NULL DEFAULT 'draft'
                        CHECK (status IN (
                            'draft', 'confirmed', 'in_production',
                            'ready', 'delivered', 'cancelled'
                        )),
    subtotal        REAL NOT NULL DEFAULT 0.0,
    discount_amount REAL NOT NULL DEFAULT 0.0,
    tax_rate        REAL NOT NULL DEFAULT 0.13,
    tax_amount      REAL NOT NULL DEFAULT 0.0,
    total_amount    REAL NOT NULL DEFAULT 0.0,
    -- Profitability snapshot at confirmation
    food_cost_total REAL NOT NULL DEFAULT 0.0,
    gross_margin    REAL NOT NULL DEFAULT 0.0,
    special_notes   TEXT,
    needs_delivery  INTEGER NOT NULL DEFAULT 0,
    delivery_address TEXT,
    delivery_fee    REAL NOT NULL DEFAULT 0.0,
    delivery_zone   TEXT,
    order_type      TEXT NOT NULL DEFAULT 'regular'
                        CHECK (order_type IN ('regular', 'special')),
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

-- =============================================================================
-- ORDER_ITEMS
-- =============================================================================

CREATE TABLE IF NOT EXISTS order_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id        INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    menu_item_id    INTEGER REFERENCES menu_items(id) ON DELETE SET NULL,
    recipe_id       INTEGER REFERENCES recipes(id) ON DELETE SET NULL,
    item_name       TEXT NOT NULL DEFAULT '',
    is_custom       INTEGER NOT NULL DEFAULT 0,
    quantity        INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
    unit_price      REAL NOT NULL CHECK (unit_price >= 0),
    unit_food_cost  REAL NOT NULL DEFAULT 0.0,
    line_subtotal   REAL NOT NULL DEFAULT 0.0,
    line_food_cost  REAL NOT NULL DEFAULT 0.0,
    line_margin     REAL NOT NULL DEFAULT 0.0,
    special_request TEXT,
    notes           TEXT
);

-- =============================================================================
-- FEEDBACK
-- =============================================================================

CREATE TABLE IF NOT EXISTS feedback (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id     INTEGER REFERENCES customers(id) ON DELETE SET NULL,
    order_id        INTEGER REFERENCES orders(id) ON DELETE SET NULL,
    menu_item_id    INTEGER REFERENCES menu_items(id) ON DELETE SET NULL,
    recipe_id       INTEGER REFERENCES recipes(id) ON DELETE SET NULL,
    rating          INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment         TEXT,
    locale          TEXT NOT NULL DEFAULT 'en' CHECK (locale IN ('en', 'pt')),
    would_reorder   INTEGER,
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

-- =============================================================================
-- INDEXES
-- =============================================================================

CREATE INDEX IF NOT EXISTS idx_ingredients_supplier
    ON ingredients (preferred_supplier_id);

CREATE INDEX IF NOT EXISTS idx_ingredients_category
    ON ingredients (category);

CREATE INDEX IF NOT EXISTS idx_recipe_ingredients_recipe
    ON recipe_ingredients (recipe_id, sort_order);

CREATE INDEX IF NOT EXISTS idx_recipe_ingredients_ingredient
    ON recipe_ingredients (ingredient_id);

CREATE INDEX IF NOT EXISTS idx_menu_items_menu
    ON menu_items (menu_id, sort_order);

CREATE INDEX IF NOT EXISTS idx_menu_items_recipe
    ON menu_items (recipe_id);

CREATE INDEX IF NOT EXISTS idx_menus_week
    ON menus (week_start, status);

CREATE INDEX IF NOT EXISTS idx_inventory_ingredient
    ON inventory (ingredient_id);

CREATE INDEX IF NOT EXISTS idx_inventory_low_stock
    ON inventory (ingredient_id, quantity_on_hand, reorder_point);

CREATE TABLE IF NOT EXISTS inventory_purchases (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ingredient_id   INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    supplier_id     INTEGER REFERENCES suppliers(id) ON DELETE SET NULL,
    quantity        REAL NOT NULL CHECK (quantity > 0),
    unit            TEXT NOT NULL,
    unit_cost       REAL NOT NULL DEFAULT 0,
    total_cost      REAL NOT NULL DEFAULT 0,
    purchased_at    TEXT NOT NULL DEFAULT (datetime('now')),
    notes           TEXT
);

CREATE INDEX IF NOT EXISTS idx_inventory_purchases_ingredient
    ON inventory_purchases (ingredient_id, purchased_at DESC);

CREATE INDEX IF NOT EXISTS idx_orders_customer
    ON orders (customer_id, order_date DESC);

CREATE INDEX IF NOT EXISTS idx_orders_delivery
    ON orders (delivery_date, status);

CREATE INDEX IF NOT EXISTS idx_order_items_order
    ON order_items (order_id);

CREATE INDEX IF NOT EXISTS idx_feedback_customer
    ON feedback (customer_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_feedback_menu_item
    ON feedback (menu_item_id, rating);