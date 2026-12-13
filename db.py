from mysql.connector import connect
def creatconn():
    try:
        conn=connect(
            host="127.0.0.1",
            user="root",
            password="1825",
            database="findit"
        )
        if conn.is_connected():
            print("database connected")
        return conn
    except Exception as e:
        print(e)
creatconn()