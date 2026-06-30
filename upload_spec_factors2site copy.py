import time
import pyodbc
import requests
from datetime import datetime, timedelta
import jdatetime
# ================== CONFIG ==================
server = r'SERVER\AMINPARDAZ'
database = 'foodsoft140401'
driver = '{ODBC Driver 17 for SQL Server}'
API_URL = 'https://seketalamanager.ir/data_analysis/api/receive-invoice/'
API_KEY = 'SECRET123'
columns = ['factnum', 'dat','tim', 'total', 'kname','nahveh', 'tel', 'adress']

connection_string = (
    f'DRIVER={driver};'
    f'SERVER={server};'
    f'DATABASE={database};'
    f'Trusted_Connection=yes;'
)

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



# def denormalize_jalali_date(date_value):
#     """Ensure Jalali date is string yyyy-mm-dd"""
#     if isinstance(date_value, str):
#         return date_value.replace('-', '/')  # unify format
#     return str(date_value)

def denormalize_jalali_date(jalali_date: str) -> str:
    """
    Convert '1404/2/2' → '04/02/02'
    """
    # Replace / with -
    parts = jalali_date.replace('-', '/').split('/')
    if len(parts) != 3:
        raise ValueError("Invalid Jalali date format")
    
    jy, jm, jd = parts
    # Take last 2 digits of year, pad month/day
    short_year = jy[-2:]
    short_month = jm.zfill(2)
    short_day = jd.zfill(2)
    
    return f"{short_year}/{short_month}/{short_day}"


def func_correct_current(date_value):
    if isinstance(date_value, str):
        return date_value.replace('', '-')  # unify format
    return str(date_value)


def increment_jalali_date(jalali_date_str):
    """Increase Jalali date by one day (naive, assumes yyyy-mm-dd)"""
    # Split
    jy, jm, jd = map(int, jalali_date_str.split('-'))
    # Simple increment (works for all months except end of month)
    # Better: use jdatetime if you want accurate month-end handling
    import jdatetime
    dt = jdatetime.date(jy, jm, jd) + jdatetime.timedelta(days=1)
    return dt.strftime('%Y-%m-%d')

# ================== MAIN ==================
def send_invoices_by_date(start_jalali="1404/01/01", end_jalali=None):
    """Send invoices from start_jalali to end_jalali (both Jalali dates)"""
    start_date = start_jalali.replace('/', '-')
    if end_jalali:
        end_date = end_jalali.replace('/', '-')
    else:
        # today in Jalali
        import jdatetime
        today = jdatetime.date.today()
        end_date = today.strftime('%Y-%m-%d')

    conn = pyodbc.connect(connection_string)
    cursor = conn.cursor()
    current = start_date

    error_factors = []


    from missed import missed


    spec_factors = missed

    for factor in spec_factors:


        cursor.execute(f"""
            SELECT {",".join(columns)}
            FROM fact
            WHERE factnum = ?
        """, factor)

        rows = cursor.fetchall()
        for row in rows:
            factnum, dat, tim, total, kname,nahveh, tel, adress = row
            
            
            
            
            # Suppose you have a table 'fact_items' with columns: invoice_number, food, price, quantity
            cursor_items = conn.cursor()

            invoice_number = factnum  # current invoice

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
                    print('What the fuck')
            
            
            
            
            
            
            payload = {
                "invoice_number": str(factnum),
                "name" : kname,
                "nahveh" : nahveh,
                "phone": tel,
                "date": str(short_str_to_jalali_date(dat)),
                "time": tim,
                "total_price": int(total),
                "items": items
            }
            headers = {"Content-Type": "application/json", "X-API-KEY": API_KEY}
            try:
                response = requests.post(API_URL, json=payload, headers=headers, timeout=30)
                if response.status_code in (200, 201):
                    print(f"✔ Sent invoice {factnum}")
                else:
                    print(f"✖ Failed {factnum} → {response.text}")
                    error_factors.append(factnum)
            except Exception as e:
                print(f"⚠ Error sending {factnum}:", e)
                error_factors.append(factnum)




    conn.close()


    print(error_factors)

# ================== RUN ==================
if __name__ == "__main__":
    send_invoices_by_date(start_jalali="1404/01/01")
