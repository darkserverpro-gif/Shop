import sqlite3

class Database:
    def __init__(self, path: str):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS categories (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT NOT NULL,
                emoji       TEXT DEFAULT '📦',
                description TEXT DEFAULT '',
                parent_id   INTEGER DEFAULT NULL,
                position    INTEGER DEFAULT 0,
                active      INTEGER DEFAULT 1,
                FOREIGN KEY(parent_id) REFERENCES categories(id)
            );

            CREATE TABLE IF NOT EXISTS products (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT NOT NULL,
                description TEXT DEFAULT '',
                price       REAL NOT NULL,
                currency    TEXT DEFAULT 'EUR',
                category_id INTEGER NOT NULL,
                stock       INTEGER DEFAULT -1,
                role_id     TEXT,
                file_url    TEXT,
                active      INTEGER DEFAULT 1,
                created_at  TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(category_id) REFERENCES categories(id)
            );

            CREATE TABLE IF NOT EXISTS cart (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    TEXT NOT NULL,
                product_id INTEGER NOT NULL,
                quantity   INTEGER DEFAULT 1,
                FOREIGN KEY(product_id) REFERENCES products(id)
            );

            CREATE TABLE IF NOT EXISTS orders (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT NOT NULL,
                product_id  INTEGER NOT NULL,
                quantity    INTEGER DEFAULT 1,
                total_price REAL NOT NULL,
                currency    TEXT DEFAULT 'EUR',
                payment_ref TEXT,
                status      TEXT DEFAULT 'pending',
                created_at  TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(product_id) REFERENCES products(id)
            );

            CREATE TABLE IF NOT EXISTS tickets (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    TEXT NOT NULL,
                channel_id TEXT,
                order_id   INTEGER,
                status     TEXT DEFAULT 'open',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS logs (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                action     TEXT NOT NULL,
                user_id    TEXT,
                details    TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)
        self.conn.commit()

    # ── Categories ────────────────────────────────────────────────────────────
    def get_root_categories(self):
        return self.conn.execute(
            "SELECT * FROM categories WHERE parent_id IS NULL AND active=1 ORDER BY position,name"
        ).fetchall()

    def get_subcategories(self, parent_id: int):
        return self.conn.execute(
            "SELECT * FROM categories WHERE parent_id=? AND active=1 ORDER BY position,name",
            (parent_id,)
        ).fetchall()

    def get_category(self, cat_id: int):
        return self.conn.execute("SELECT * FROM categories WHERE id=?", (cat_id,)).fetchone()

    def get_all_categories_flat(self):
        return self.conn.execute(
            "SELECT c.*, p.name as parent_name FROM categories c "
            "LEFT JOIN categories p ON c.parent_id = p.id "
            "ORDER BY c.parent_id NULLS FIRST, c.position, c.name"
        ).fetchall()

    def add_category(self, name, emoji, description, parent_id=None, position=0):
        c = self.conn.cursor()
        c.execute(
            "INSERT INTO categories (name,emoji,description,parent_id,position) VALUES (?,?,?,?,?)",
            (name, emoji, description, parent_id, position)
        )
        self.conn.commit()
        return c.lastrowid

    def remove_category(self, cat_id: int):
        # Récursif : sous-catégories + produits
        for sub in self.get_subcategories(cat_id):
            self.remove_category(sub["id"])
        self.conn.execute("UPDATE products SET active=0 WHERE category_id=?", (cat_id,))
        self.conn.execute("UPDATE categories SET active=0 WHERE id=?", (cat_id,))
        self.conn.commit()

    def count_products_in_category(self, cat_id: int):
        direct = self.conn.execute(
            "SELECT COUNT(*) FROM products WHERE category_id=? AND active=1", (cat_id,)
        ).fetchone()[0]
        for sub in self.get_subcategories(cat_id):
            direct += self.count_products_in_category(sub["id"])
        return direct

    # ── Products ──────────────────────────────────────────────────────────────
    def get_products_paged(self, cat_id: int, page=0, per_page=8):
        offset = page * per_page
        rows = self.conn.execute(
            "SELECT * FROM products WHERE category_id=? AND active=1 ORDER BY name LIMIT ? OFFSET ?",
            (cat_id, per_page, offset)
        ).fetchall()
        total = self.conn.execute(
            "SELECT COUNT(*) FROM products WHERE category_id=? AND active=1", (cat_id,)
        ).fetchone()[0]
        return rows, total

    def search_products(self, query: str, page=0, per_page=8):
        like = f"%{query}%"
        rows = self.conn.execute(
            "SELECT p.*, c.name as cat_name, c.emoji as cat_emoji FROM products p "
            "JOIN categories c ON p.category_id=c.id "
            "WHERE (p.name LIKE ? OR p.description LIKE ?) AND p.active=1 "
            "ORDER BY p.name LIMIT ? OFFSET ?",
            (like, like, per_page, page * per_page)
        ).fetchall()
        total = self.conn.execute(
            "SELECT COUNT(*) FROM products WHERE (name LIKE ? OR description LIKE ?) AND active=1",
            (like, like)
        ).fetchone()[0]
        return rows, total

    def get_product(self, pid: int):
        return self.conn.execute(
            "SELECT p.*, c.name as cat_name, c.emoji as cat_emoji FROM products p "
            "JOIN categories c ON p.category_id=c.id WHERE p.id=?", (pid,)
        ).fetchone()

    def add_product(self, name, description, price, currency, cat_id, stock, role_id, file_url):
        c = self.conn.cursor()
        c.execute(
            "INSERT INTO products (name,description,price,currency,category_id,stock,role_id,file_url) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (name, description, price, currency, cat_id, stock, role_id, file_url)
        )
        self.conn.commit()
        return c.lastrowid

    def remove_product(self, pid: int):
        self.conn.execute("UPDATE products SET active=0 WHERE id=?", (pid,))
        self.conn.commit()

    def update_stock(self, pid: int, delta: int):
        self.conn.execute(
            "UPDATE products SET stock=stock+? WHERE id=? AND stock!=-1", (delta, pid)
        )
        self.conn.commit()

    def get_all_products_admin(self, page=0, per_page=10):
        rows = self.conn.execute(
            "SELECT p.*, c.name as cat_name, c.emoji as cat_emoji FROM products p "
            "JOIN categories c ON p.category_id=c.id "
            "ORDER BY c.name, p.name LIMIT ? OFFSET ?",
            (per_page, page * per_page)
        ).fetchall()
        total = self.conn.execute("SELECT COUNT(*) FROM products WHERE active=1").fetchone()[0]
        return rows, total

    # ── Cart ──────────────────────────────────────────────────────────────────
    def get_cart(self, user_id: str):
        return self.conn.execute(
            "SELECT c.*, p.name, p.price, p.currency, p.stock "
            "FROM cart c JOIN products p ON c.product_id=p.id WHERE c.user_id=?",
            (user_id,)
        ).fetchall()

    def add_to_cart(self, user_id: str, pid: int, qty=1):
        ex = self.conn.execute(
            "SELECT id FROM cart WHERE user_id=? AND product_id=?", (user_id, pid)
        ).fetchone()
        if ex:
            self.conn.execute("UPDATE cart SET quantity=quantity+? WHERE id=?", (qty, ex["id"]))
        else:
            self.conn.execute("INSERT INTO cart (user_id,product_id,quantity) VALUES (?,?,?)",
                              (user_id, pid, qty))
        self.conn.commit()

    def remove_from_cart(self, user_id: str, pid: int):
        self.conn.execute("DELETE FROM cart WHERE user_id=? AND product_id=?", (user_id, pid))
        self.conn.commit()

    def clear_cart(self, user_id: str):
        self.conn.execute("DELETE FROM cart WHERE user_id=?", (user_id,))
        self.conn.commit()

    # ── Orders ────────────────────────────────────────────────────────────────
    def create_order(self, user_id, pid, qty, total, currency):
        c = self.conn.cursor()
        c.execute(
            "INSERT INTO orders (user_id,product_id,quantity,total_price,currency) VALUES (?,?,?,?,?)",
            (user_id, pid, qty, total, currency)
        )
        self.conn.commit()
        return c.lastrowid

    def update_order_status(self, oid: int, status: str, ref: str = None):
        if ref:
            self.conn.execute("UPDATE orders SET status=?,payment_ref=? WHERE id=?", (status, ref, oid))
        else:
            self.conn.execute("UPDATE orders SET status=? WHERE id=?", (status, oid))
        self.conn.commit()

    def get_user_orders(self, user_id: str):
        return self.conn.execute(
            "SELECT o.*, p.name FROM orders o JOIN products p ON o.product_id=p.id "
            "WHERE o.user_id=? ORDER BY o.created_at DESC", (user_id,)
        ).fetchall()

    def get_order(self, oid: int):
        return self.conn.execute(
            "SELECT o.*, p.name, p.role_id, p.file_url FROM orders o "
            "JOIN products p ON o.product_id=p.id WHERE o.id=?", (oid,)
        ).fetchone()

    def get_pending_orders(self, page=0, per_page=10):
        rows = self.conn.execute(
            "SELECT o.*, p.name as product_name FROM orders o JOIN products p ON o.product_id=p.id "
            "WHERE o.status='pending' ORDER BY o.created_at DESC LIMIT ? OFFSET ?",
            (per_page, page * per_page)
        ).fetchall()
        total = self.conn.execute(
            "SELECT COUNT(*) FROM orders WHERE status='pending'"
        ).fetchone()[0]
        return rows, total

    # ── Tickets ───────────────────────────────────────────────────────────────
    def create_ticket(self, user_id: str, order_id=None):
        c = self.conn.cursor()
        c.execute("INSERT INTO tickets (user_id,order_id) VALUES (?,?)", (user_id, order_id))
        self.conn.commit()
        return c.lastrowid

    def update_ticket_channel(self, tid: int, channel_id: str):
        self.conn.execute("UPDATE tickets SET channel_id=? WHERE id=?", (channel_id, tid))
        self.conn.commit()

    def close_ticket(self, channel_id: str):
        self.conn.execute("UPDATE tickets SET status='closed' WHERE channel_id=?", (channel_id,))
        self.conn.commit()

    def get_ticket_by_channel(self, channel_id: str):
        return self.conn.execute(
            "SELECT * FROM tickets WHERE channel_id=?", (channel_id,)
        ).fetchone()

    # ── Logs ──────────────────────────────────────────────────────────────────
    def add_log(self, action: str, user_id: str = None, details: str = None):
        self.conn.execute(
            "INSERT INTO logs (action,user_id,details) VALUES (?,?,?)", (action, user_id, details)
        )
        self.conn.commit()

    def get_logs(self, limit=50):
        return self.conn.execute(
            "SELECT * FROM logs ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
