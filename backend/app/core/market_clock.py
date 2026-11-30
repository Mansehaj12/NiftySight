from datetime import datetime, time
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

# Major NSE holidays (calendar year 2026 fixed/standard list; expandable via config)
NSE_HOLIDAYS_2026 = {
    "2026-01-26",  # Republic Day
    "2026-03-03",  # Holi
    "2026-03-26",  # Shri Ram Navami
    "2026-03-31",  # Mahavir Jayanti
    "2026-04-03",  # Good Friday
    "2026-04-14",  # Dr. Baba Saheb Ambedkar Jayanti
    "2026-05-01",  # Maharashtra Day
    "2026-05-28",  # Bakri Id
    "2026-06-26",  # Muharram
    "2026-09-14",  # Ganesh Chaturthi
    "2026-10-02",  # Mahatma Gandhi Jayanti
    "2026-10-20",  # Dussehra
    "2026-11-08",  # Diwali Laxmi Pujan
    "2026-11-10",  # Diwali-Balipratipada
    "2026-11-24",  # Guru Nanak Jayanti
    "2026-12-25",  # Christmas
}

MARKET_OPEN_TIME = time(9, 15)
MARKET_CLOSE_TIME = time(15, 30)
PREOPEN_START_TIME = time(9, 0)


def get_market_status(now: datetime | None = None) -> dict:
    current = (now or datetime.now(IST)).astimezone(IST)
    date_str = current.strftime("%Y-%m-%d")
    weekday = current.weekday()  # 0=Mon, 6=Sun
    t = current.time()

    is_weekend = weekday >= 5
    is_holiday = date_str in NSE_HOLIDAYS_2026

    if is_weekend or is_holiday:
        status = "CLOSED"
        session = "Holiday" if is_holiday else "Weekend"
    elif PREOPEN_START_TIME <= t < MARKET_OPEN_TIME:
        status = "PRE_OPEN"
        session = "Pre-Open Session"
    elif MARKET_OPEN_TIME <= t <= MARKET_CLOSE_TIME:
        status = "OPEN"
        session = "Regular Trading"
    else:
        status = "CLOSED"
        session = "After Market Hours"

    return {
        "exchange": "NSE",
        "status": status,
        "session": session,
        "is_open": status == "OPEN",
        "ist_timestamp": current.isoformat(),
        "ist_display": current.strftime("%d %b %Y, %I:%M %p IST"),
        "trading_hours": "09:15 - 15:30 IST",
    }
