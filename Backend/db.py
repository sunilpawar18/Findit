import os
from dotenv import load_dotenv
from mysql.connector import Error, connect

load_dotenv()


def creatconn():
    try:
        conn = connect(
            host=os.getenv("DB_HOST", "127.0.0.1"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", "1825"),
            database=os.getenv("DB_NAME", "findit"),
        )
        if conn.is_connected():
            print("database connected")
            return conn
    except Error as e:
        print(f"[DB ERROR] {e}")
    return None


if __name__ == "__main__":
    creatconn()
