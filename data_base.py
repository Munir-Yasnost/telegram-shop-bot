import aiosqlite
from pathlib import Path

DB_PATH = Path(__file__).with_name("bot.db")


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:

        await db.execute("""
            CREATE TABLE IF NOT EXISTS cart_items (
                user_id INTEGER NOT NULL,
                product_id TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                PRIMARY KEY (user_id, product_id)
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                phone TEXT NOT NULL,
                address TEXT NOT NULL,
                total_price INTEGER NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                status TEXT NOT NULL DEFAULT 'new'
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS order_items (
                order_id INTEGER NOT NULL,
                product_id TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                price INTEGER NOT NULL,
                PRIMARY KEY (order_id, product_id)
            )
        """)
        await db.commit()



async def add_cart_item(user_id, product_id):
    async with aiosqlite.connect(DB_PATH) as db:

        await db.execute(
        """
        INSERT INTO  cart_items(user_id, product_id, quantity)
        VALUES (?, ?, 1)
        ON CONFLICT(user_id, product_id)
        DO UPDATE SET quantity = quantity + 1
        """,
        (user_id, product_id)
        )
        await db.commit()


async def get_cart(user_id):
    async with aiosqlite.connect(DB_PATH) as db:

        async with db.execute(
            "SELECT product_id, quantity FROM cart_items WHERE user_id = ?",
            (user_id,)
        ) as cursor:
            rows = await cursor.fetchall()
    return dict(rows)


async def decrease_cart_items(user_id, product_id):
    async with aiosqlite.connect(DB_PATH) as db:

        async with db.execute(
            "SELECT quantity FROM cart_items WHERE user_id = ? AND product_id = ?",
            (user_id, product_id)
        ) as cursor:
            row = await cursor.fetchone()

        if row is None:
            return False

        if row[0] > 1:
            await db.execute(
            """
            UPDATE cart_items SET quantity = quantity - 1
            WHERE user_id = ? AND product_id = ?
            """,
            (user_id, product_id)
            )

        else:
            await db.execute(
            """
            DELETE FROM cart_items 
            WHERE user_id = ? AND product_id = ? 
            """,
            (user_id, product_id)
            )

        await db.commit()
        return True


async def delete_cart_items(user_id, product_id):
    async with aiosqlite.connect(DB_PATH) as db:

        async with db.execute(
            "SELECT quantity FROM cart_items WHERE user_id = ? AND product_id = ?",
            (user_id, product_id)
        ) as cursor:
            row = await cursor.fetchone()

        if row is None:
            return False

        else:
            await db.execute(
            """
            DELETE FROM cart_items
            WHERE user_id = ? AND product_id = ?
            """,
            (user_id, product_id)
            )
            
        await db.commit()
        return True


async def create_order(user_id, name, phone, address, products):
    async with aiosqlite.connect(DB_PATH) as db:

        await db.execute('BEGIN IMMEDIATE')

        try:

            async with db.execute(
                """
                SELECT product_id, quantity
                FROM cart_items
                WHERE user_id = ?
                """,
                (user_id,)
            ) as cursor:
                rows = await cursor.fetchall()

            if not rows:
                await db.rollback()
                return None

            total = 0
            items = []

            for product_id, quantity in rows:
                product = products.get(product_id)

                if product is None:
                    raise ValueError(f'Неизвестный товар: {product_id}')

                price = product['price']
                total += price * quantity

                items.append((product_id, quantity, price))

            cursor = await db.execute(
                """
                INSERT INTO orders 
                (user_id, name, phone, address, total_price)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, name, phone, address, total)
            )

            order_id = cursor.lastrowid

            await db.executemany(
                """
                INSERT INTO order_items (order_id, product_id, quantity, price)
                VALUES (?, ?, ?, ?)
                """,
                [
                    (order_id, product_id, quantity, price)
                    for product_id, quantity, price in items
                ]
            )

            await db.execute(
                "DELETE FROM cart_items WHERE user_id = ?",
                (user_id,)
            )

            await db.commit()
            return order_id
        
        except Exception:
            await db.rollback()
            raise


async def get_user_orders(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT id, total_price, created_at
            FROM orders
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (user_id,)
        ) as cursor:
            rows = await cursor.fetchall()

    return rows


async def get_order_details(user_id, order_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT o.id, o.created_at, o.total_price, o.status, oi.product_id, oi.quantity, oi.price 
            FROM orders AS o
            JOIN order_items AS oi
                ON o.id = oi.order_id
            WHERE o.id = ? AND o.user_id = ?
            """,
            (order_id, user_id)
        ) as cursor:
            rows = await cursor.fetchall()

        return rows


async def update_order_status(order_id, status):
    if status in ['new', 'confirmed', 'processing', 'shipping', 'delivered', 'cancelled']:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                """
                UPDATE orders SET status = ?
                WHERE id = ? 
                """,
                (status, order_id)
            ) as cursor:
                
                count = cursor.rowcount
                if count:
                    await db.commit()
                    return True  

                else:
                    return False
    else: 
        return False


async def get_all_orders():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT id, user_id, name, total_price, created_at, status 
            FROM orders
            ORDER BY id DESC
            """
        ) as cursor:
            rows = await cursor.fetchall()
    return rows


async def get_admin_order_details(order_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT o.id, o.name, o.user_id, o.phone, o.address, o.created_at, o.status, o.total_price, oi.product_id, oi.quantity, oi.price
            FROM orders AS o
            JOIN order_items AS oi
                ON o.id = oi.order_id
            WHERE o.id = ?
            """,
            (order_id,)
        ) as cursor:
            rows = await cursor.fetchall()

        return rows


async def get_orders_by_status(status):
    if status in ['new', 'confirmed', 'processing', 'shipping', 'delivered', 'cancelled']:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                """
                SELECT id, user_id, name, total_price, created_at, status 
                FROM orders
                WHERE status = ?
                ORDER BY id DESC
                """,
                (status,)
            ) as cursor:
                rows = await cursor.fetchall()

            return rows

    else:
        return False