import os
import sqlite3
from datetime import datetime, timedelta

DB_PATH = r"eden.db"

def setup_database():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS voice_channels (
            channel_id INTEGER PRIMARY KEY,
            guild_id INTEGER,
            created_at TIMESTAMP,
            expire_at TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS currency (
            user_id INTEGER PRIMARY KEY,
            balance INTEGER DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS call_durations (
            user_id INTEGER PRIMARY KEY,
            total_minutes INTEGER DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_xp (
            user_id INTEGER PRIMARY KEY,
            total_xp INTEGER DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_xp2 (
            user_id INTEGER PRIMARY KEY,
            total_xp2 INTEGER DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS secret_subscription (
            user_id INTEGER PRIMARY KEY,
            start_time TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS twoshot_subscription (
            user_id INTEGER PRIMARY KEY,
            star_time TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS role_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            guild_id INTEGER NOT NULL,
            role_id INTEGER NOT NULL,
            assigned_at TIMESTAMP NOT NULL,
            expire_at TIMESTAMP NOT NULL
        )
    """)


    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_xp3 (
            user_id INTEGER PRIMARY KEY,
            total_xp3 INTEGER DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_xp4 (
            user_id INTEGER PRIMARY KEY,
            total_xp4 INTEGER DEFAULT 0
        )
    """)
    # 経費追加用
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            note TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
 
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS managers (
            user_id INTEGER PRIMARY KEY
        )
    ''')



    conn.commit()
    conn.close()

def connect_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def add_expire_at_to_voice_channels():
    """
    voice_channels テーブルに expire_at カラムを追加するマイグレーションスクリプト。
    """
    with connect_db() as conn:
        cursor = conn.cursor()
        try:
            cursor.execute("ALTER TABLE voice_channels ADD COLUMN expire_at TIMESTAMP")
            conn.commit()
            print("[INFO] 'expire_at' カラムを voice_channels テーブルに追加しました。")
        except sqlite3.OperationalError as e:
            if "duplicate column name" in str(e):
                print("[INFO] 'expire_at' カラムは既に存在します。")
            else:
                raise e

setup_database()

def add_channel(channel_id, guild_id, created_at, expire_at=None):
    """
    チャンネル情報をデータベースに追加。
    :param channel_id: チャンネルID
    :param guild_id: ギルドID
    :param created_at: 作成時刻
    :param expire_at: 有効期限 (デフォルトはNone)
    """
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO voice_channels (channel_id, guild_id, created_at, expire_at)
            VALUES (?, ?, ?, ?)
        """, (channel_id, guild_id, created_at.isoformat(), expire_at.isoformat() if expire_at else None))
        conn.commit()

def get_old_channels(threshold_time):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT channel_id FROM voice_channels WHERE created_at <= ?", (threshold_time,))
    old_channels = cursor.fetchall()
    conn.close()
    return [channel[0] for channel in old_channels]

def delete_channel_from_db(channel_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM voice_channels WHERE channel_id = ?", (channel_id,))
    conn.commit()
    conn.close()

def get_expired_channels(current_time):
    """
    期限切れのボイスチャンネルを取得。
    :param current_time: 現在時刻
    :return: 期限切れチャンネルのIDリスト
    """
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT channel_id 
            FROM voice_channels 
            WHERE expire_at IS NOT NULL AND expire_at <= ?
        """, (current_time.isoformat(),))
        expired_channels = cursor.fetchall()
        return [channel["channel_id"] for channel in expired_channels]

def delete_channel_with_id(channel_id):
    """
    チャンネル情報をデータベースから削除。
    :param channel_id: 削除対象チャンネルID
    """
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            DELETE FROM voice_channels 
            WHERE channel_id = ?
        """, (channel_id,))
        conn.commit()

def get_balance(user_id: int) -> int:
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT balance FROM currency WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        return result[0] if result else 0

def add_balance(user_id: int, amount: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO currency (user_id, balance) VALUES (?, ?)", (user_id, 0))
        cursor.execute("UPDATE currency SET balance = balance + ? WHERE user_id = ?", (amount, user_id))
        conn.commit()

def remove_balance(user_id: int, amount: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO currency (user_id, balance) VALUES (?, ?)", (user_id, 0))

        cursor.execute("SELECT balance FROM currency WHERE user_id = ?", (user_id,))
        before = cursor.fetchone()
        print(f"[DEBUG] remove_balance: 実行前 balance = {before[0] if before else 'なし'}")

        cursor.execute("UPDATE currency SET balance = balance - ? WHERE user_id = ?", (amount, user_id))
        conn.commit()

        cursor.execute("SELECT balance FROM currency WHERE user_id = ?", (user_id,))
        after = cursor.fetchone()
        print(f"[DEBUG] remove_balance: 実行後 balance = {after[0] if after else 'なし'}")

def set_balance(user_id: int, amount: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO currency (user_id, balance) VALUES (?, ?)", (user_id, amount))
        conn.commit()

def add_call_duration(user_id: int, minutes: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO call_durations (user_id, total_minutes)
            VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                total_minutes = total_minutes + ?
        """, (user_id, minutes, minutes))

def get_total_call_time(user_id: int) -> str:
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT total_minutes FROM call_durations WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        total_minutes = result[0] if result else 0
        hours, minutes = divmod(total_minutes, 60)
        return f"{hours}時間{minutes}分"

def add_xp(user_id: int, amount: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO user_xp (user_id, total_xp)
            VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                total_xp = total_xp + ?
        """, (user_id, amount, amount))

def get_total_xp(user_id: int) -> int:
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT total_xp FROM user_xp WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        return result["total_xp"] if result else 0




##xp3関連
def add_xp3(user_id: int, amount: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO user_xp3 (user_id, total_xp3)
            VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                total_xp3 = total_xp3 + ?
        """, (user_id, amount, amount))

def get_total_xp3(user_id: int) -> int:
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT total_xp3 FROM user_xp3 WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        return result["total_xp3"] if result else 0

def reset_xp3(user_id: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE user_xp3 SET total_xp3 = 0 WHERE user_id = ?", (user_id,))
        conn.commit()

# XP4関連
def add_xp4(user_id: int, amount: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO user_xp4 (user_id, total_xp4)
            VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                total_xp4 = total_xp4 + ?
        """, (user_id, amount, amount))

def get_total_xp4(user_id: int) -> int:
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT total_xp4 FROM user_xp4 WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        return result["total_xp4"] if result else 0

def reset_xp4(user_id: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE user_xp4 SET total_xp4 = 0 WHERE user_id = ?", (user_id,))
        conn.commit()


def add_secret_subscription(user_id: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO secret_subscription (user_id, start_time)
            VALUES (?, ?)
        """, (user_id, datetime.now()))
        conn.commit()



def has_active_secret_subscription(user_id: int) -> bool:
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT start_time FROM secret_subscription WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        if row:
            start_time = datetime.fromisoformat(row["start_time"])
            return datetime.now() < start_time + timedelta(days=30)
        return False

def add_twoshot_subscription(user_id: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO twoshot_subscription (user_id, star_time)
            VALUES (?, ?)
        """, (user_id, datetime.now()))
        conn.commit()

def has_active_twoshot_subscription(user_id: int) -> bool:
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT star_time FROM twoshot_subscription WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        if row:
            start_time = datetime.fromisoformat(row["star_time"])
            return datetime.now() < start_time + timedelta(days=30)
        return False

def delete_expired_subscriptions():
    with connect_db() as conn:
        cursor = conn.cursor()
        threshold = datetime.now() - timedelta(days=30)
        cursor.execute("DELETE FROM secret_subscription WHERE start_time <= ?", (threshold,))
        conn.commit()

def reset_xp(user_id: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE user_xp SET total_xp = 0 WHERE user_id = ?", (user_id,))
        conn.commit()

def add_xp2(user_id: int, amount: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO user_xp2 (user_id, total_xp2)
            VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                total_xp2 = total_xp2 + ?
        """, (user_id, amount, amount))

def get_total_xp2(user_id: int) -> int:
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT total_xp2 FROM user_xp2 WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        return result["total_xp2"] if result else 0

def reset_xp2(user_id: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE user_xp2 SET total_xp2 = 0 WHERE user_id = ?", (user_id,))
        conn.commit()

def add_role_assignment(user_id: int, guild_id: int, role_id: int, expire_at: datetime):
    """role_assignments に新規レコードを追加する（expire_at: datetime）"""
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO role_assignments (user_id, guild_id, role_id, assigned_at, expire_at)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, guild_id, role_id, datetime.now().isoformat(), expire_at.isoformat()))
        conn.commit()
        return cursor.lastrowid

def get_expired_role_assignments(threshold_time: datetime):
    """expire_at <= threshold_time の行を返す。戻り値は sqlite3.Row のリスト"""
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM role_assignments WHERE expire_at <= ?", (threshold_time.isoformat(),))
        rows = cursor.fetchall()
        return rows

def delete_role_assignment_by_id(assign_id: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM role_assignments WHERE id = ?", (assign_id,))
        conn.commit()

def delete_role_assignments_for_user_role(user_id: int, role_id: int, guild_id: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM role_assignments WHERE user_id = ? AND role_id = ? AND guild_id = ?",
                       (user_id, role_id, guild_id))
        conn.commit()

def get_active_role_assignments_for_user(user_id: int):
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM role_assignments WHERE user_id = ?", (user_id,))
        return cursor.fetchall()




def get_expense_balance(user_id):
    """経費残高を取得"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT SUM(amount) FROM expenses WHERE user_id = ?
    ''', (user_id,))
    
    result = cursor.fetchone()[0]
    conn.close()
    
    return result if result else 0

def add_expense(user_id, amount, note=None):
    """経費を追加"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO expenses (user_id, amount, note)
        VALUES (?, ?, ?)
    ''', (user_id, amount, note))
    
    conn.commit()
    conn.close()

def remove_expense(user_id, amount, note=None):
    """経費を使用（減算）"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO expenses (user_id, amount, note)
        VALUES (?, ?, ?)
    ''', (user_id, -amount, note))
    
    conn.commit()
    conn.close()

def get_expense_history(user_id, limit=10):
    """経費履歴を取得"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT amount, note, timestamp
        FROM expenses
        WHERE user_id = ? 
        ORDER BY timestamp DESC
        LIMIT ?
    ''', (user_id, limit))
    
    results = cursor.fetchall()
    conn.close()
    
    return results

def is_manager(user_id):
    """支配人かどうか確認"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('SELECT user_id FROM managers WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()
    conn.close()
    
    return result is not None

def add_manager(user_id):
    """支配人を追加"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('INSERT OR IGNORE INTO managers (user_id) VALUES (?)', (user_id,))
    
    conn.commit()
    conn.close()

def remove_manager(user_id):
    """支配人を解除"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('DELETE FROM managers WHERE user_id = ?', (user_id,))
    
    conn.commit()
    conn.close()

def get_all_managers():
    """全支配人のリストを取得"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('SELECT user_id FROM managers')
    results = cursor.fetchall()
    conn.close()
    
    return [row[0] for row in results]