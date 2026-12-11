"""Day-first Gregorian dates for user interfaces; ISO remains valid for URLs."""
from datetime import date, datetime
import re


def parse_user_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    value = value.strip()
    for pattern, fmt in ((r'\d{2}/\d{2}/\d{4}', '%d/%m/%Y'),
                         (r'\d{8}', '%d%m%Y'), (r'\d{4}-\d{2}-\d{2}', '%Y-%m-%d')):
        if re.fullmatch(pattern, value):
            try:
                return datetime.strptime(value, fmt).date()
            except ValueError:
                return None
    return None


def display_date(value):
    parsed = parse_user_date(value)
    return parsed.strftime('%d/%m/%Y') if parsed else ''
