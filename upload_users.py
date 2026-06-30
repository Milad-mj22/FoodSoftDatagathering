import time
import pyodbc
import requests
from datetime import datetime, timedelta
import jdatetime
import logging
import os
import traceback

# ================== CONFIG ==================
server = r'SERVER\AMINPARDAZ'
database = 'foodsoft140501'
driver = '{ODBC Driver 17 for SQL Server}'
API_URL = 'https://seketalamanager.ir/data_analysis/api/receive-user/'
# API_URL = 'http://37.255.213.180:8200//data_analysis/api/receive-invoice/'
API_KEY = 'SECRET123'
columns = ['name', 'semat','sematid','tel', 'eshterak']

connection_string = (
    f'DRIVER={driver};'
    f'SERVER={server};'
    f'DATABASE={database};'
    f'Trusted_Connection=yes;'
)

# ================== LOGGING ==================
LOG_DIR = "logs"

os.makedirs(LOG_DIR, exist_ok=True)

now_jalali = jdatetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')

LOG_FILE = os.path.join(LOG_DIR, f"run_{now_jalali}.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler()  # Also prints to console
    ]
)

logger = logging.getLogger(__name__)



# ================== MAIN ==================
def send_users():
    """Send invoices from start_jalali to end_jalali (both Jalali dates)"""

    logger.info(f"Processing send_users")

    conn = pyodbc.connect(connection_string)
    cursor = conn.cursor()


    try:
        cursor.execute(f"""
            SELECT {",".join(columns)}
            FROM personel
        
        """)

        rows = cursor.fetchall()
        logger.info(f"{len(rows)} users found for {rows}")

        for row in rows:

            name, semat, sematid,tel, eshterak= row
            cursor_items = conn.cursor()


            payload = {
                "name":name,
                "semat": semat,
                "sematid": sematid,
                "phone": '09131111111',
                "eshterak": str(eshterak)

            }
            headers = {
                "Content-Type": "application/json",
                "X-API-KEY": "SECRET123"
            }


            for i in range(5):
                try:
                    response = requests.post(API_URL, json=payload, headers=headers, timeout=30)
                    if response.status_code in (200, 201):
                        logger.info(f"Sent user {name}")
                        break
                    else:
                        logger.error(f"Failed user {name} | Status={response.status_code} | Response={response.text}")
                except Exception as e:
                    logger.error(f"Exception sending user {name}")
                    logger.error(traceback.format_exc())

            time.sleep(0.3)

    except Exception as e:
        logger.error(f"Exception processing ")
        logger.error(traceback.format_exc())


    conn.close()

    logger.info("===== User sender finished =====")

# ================== RUN ==================
if __name__ == "__main__":



    # yesterday_jalali="1404/12/03"
    logger.info("===== Users sender started =====")
    send_users()
    # send_invoices_by_date(start_jalali=yesterday_jalali)
