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
API_URL = 'http://37.255.255.51:8900/data_analysis/api/receive-invoice/'
# API_URL = 'http://37.255.213.180:8200//data_analysis/api/receive-invoice/'
API_KEY = 'SECRET123'
columns = ['factnum', 'dat', 'tim', 'total', 'kname', 'nahveh',\
            'tel', 'adress', 'takhfif', 'peyk', 'edition',"moshtarak",\
            'serv','pnum','shomareh_pos','mablagh_pos','hazineh_peyk','naghdi',\
            'nonaghdi','mandeh']
connection_string = (
    f'DRIVER={driver};'
    f'SERVER={server};'
    f'DATABASE={database};'
    f'Trusted_Connection=yes;'
)

# ================== LOGGING ==================
LOG_DIR = "logs"
MISSED_DIR = "missed_factors"

os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(MISSED_DIR, exist_ok=True)

now_jalali = jdatetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')

LOG_FILE = os.path.join(LOG_DIR, f"run_{now_jalali}.log")
MISSED_FILE = os.path.join(MISSED_DIR, f"missed_{now_jalali}.txt")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler()  # Also prints to console
    ]
)

logger = logging.getLogger(__name__)

# ================== HELPERS ==================
def normalize_jalali_date(date_value):
    """Ensure Jalali date is string yyyy-mm-dd"""
    if isinstance(date_value, str):
        return date_value.replace('/', '-')  # unify format
    return str(date_value)

def short_str_to_jalali_date(short_str: str) -> jdatetime.date:
    """
    Convert '04-01-01' → jdatetime.date(1404, 1, 1)
    Assumes the year is in 2-digit format (e.g., '04' → 1404)
    """
    parts = short_str.replace('/', '-').split('-')
    if len(parts) != 3:
        raise ValueError("Invalid date format, expected YY-MM-DD")
    
    yy, mm, dd = parts
    year = 1400 + int(yy)  # Adjust 2-digit year to 14XX
    month = int(mm)
    day = int(dd)
    
    return jdatetime.date(year, month, day)

def denormalize_jalali_date(jalali_date: str) -> str:
    """
    Convert '1404/2/2' → '04/02/02'
    """
    parts = jalali_date.replace('-', '/').split('/')
    if len(parts) != 3:
        raise ValueError("Invalid Jalali date format")
    
    jy, jm, jd = parts
    short_year = jy[-2:]
    short_month = jm.zfill(2)
    short_day = jd.zfill(2)
    
    return f"{short_year}/{short_month}/{short_day}"

def func_correct_current(date_value):
    if isinstance(date_value, str):
        return date_value.replace('', '-')  # unify format
    return str(date_value)

def increment_jalali_date(jalali_date_str):
    """Increase Jalali date by one day"""
    jy, jm, jd = map(int, jalali_date_str.split('-'))
    dt = jdatetime.date(jy, jm, jd) + jdatetime.timedelta(days=1)
    return dt.strftime('%Y-%m-%d')

# ================== MAIN ==================
def send_invoices_by_date(start_jalali="1404/01/01", end_jalali=None):
    """Send invoices from start_jalali to end_jalali (both Jalali dates)"""

    start_date = start_jalali.replace('/', '-')

    if end_jalali:
        end_date = end_jalali.replace('/', '-')
    else:
        today = jdatetime.date.today()
        yesterday = today - jdatetime.timedelta(days=1)
        end_date = yesterday.strftime('%Y-%m-%d')

    logger.info(f"Processing invoices from {start_date} to {end_date}")

    conn = pyodbc.connect(connection_string)
    cursor = conn.cursor()
    current = start_date
    error_factors = []

    while current <= end_date:
        next_day = increment_jalali_date(current)
        correct_current = func_correct_current(current)

        try:
            cursor.execute(f"""
                SELECT {",".join(columns)}
                FROM fact
                WHERE dat >= ? AND dat < ? AND factnum = 46927
            
            """, denormalize_jalali_date(current), denormalize_jalali_date(next_day))

            rows = cursor.fetchall()
            logger.info(f"{len(rows)} invoices found for {current}")

            for row in rows:
                factnum, dat, tim, total, kname, nahveh,\
                tel, adress, takhfif, peyk,edition,moshtarak,\
                serv,pnum,shomareh_pos,mablagh_pos,hazineh_peyk,naghdi,\
                nonaghdi,mandeh = row
                cursor_items = conn.cursor()
                invoice_number = factnum

                cursor_items.execute("""
                    SELECT kcod, tedad, takfi
                    FROM factor
                    WHERE factnum = ?
                """, invoice_number)

                items = []
                for kcod, tedad, takfi in cursor_items.fetchall():
                    items.append({
                        "food": kcod,
                        "price": int(takfi),
                        "quantity": int(tedad)
                    })
                    if int(tedad) == 0:
                        logger.warning(f"Quantity is zero for invoice {factnum}")

                payload = {
                    "invoice_number": str(factnum),
                    "name": kname,
                    "nahveh": nahveh,
                    "phone": tel,
                    "date": str(short_str_to_jalali_date(dat)),
                    "time": tim,
                    "total_price": int(total),
                    "takhfif": float(takhfif) if takhfif else 0,
                    "peyk": peyk,
                    "items": items,
                    "moshtarak":moshtarak ,
                    "serv": serv,
                    "pnum": pnum,
                    "shomareh_pos": shomareh_pos,
                    "mablagh_pos": int(mablagh_pos),
                    "hazineh_peyk": int(hazineh_peyk),
                    "naghdi": int(naghdi),
                    "nonaghdi": int(nonaghdi),
                    "mandeh": int(mandeh),
                }

                headers = {"Content-Type": "application/json", "X-API-KEY": API_KEY}

                for i in range(5):
                    try:
                        response = requests.post(API_URL, json=payload, headers=headers, timeout=30)
                        if response.status_code in (200, 201):
                            logger.info(f"Sent invoice {factnum}")
                            break
                        else:
                            logger.error(f"Failed invoice {factnum} | Status={response.status_code} | Response={response.text}")
                            error_factors.append(str(factnum))
                    except Exception as e:
                        logger.error(f"Exception sending invoice {factnum}")
                        logger.error(traceback.format_exc())
                        error_factors.append(str(factnum))

                time.sleep(0.3)

        except Exception as e:
            logger.error(f"Exception processing date {current}")
            logger.error(traceback.format_exc())
            error_factors.append(f"Date-{current}")

        current = next_day

    conn.close()

    if error_factors:
        with open(MISSED_FILE, "w", encoding="utf-8") as f:
            for fact in error_factors:
                f.write(f"{fact}\n")
        logger.warning(f"{len(error_factors)} invoices failed. Saved to {MISSED_FILE}")
    else:
        logger.info("All invoices sent successfully")

    logger.info("===== Invoice sender finished =====")

# ================== RUN ==================
if __name__ == "__main__":

    yesterday_jalali = (
        jdatetime.date.today() - jdatetime.timedelta(days=0)
    ).strftime('%Y/%m/%d')

    yesterday_jalali="1405/01/15"
    logger.info("===== Invoice sender started =====")
    send_invoices_by_date(start_jalali=yesterday_jalali)
