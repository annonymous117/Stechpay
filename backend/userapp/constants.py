DEFAULT_DEPARTMENTS = {
    "CSC": "Computer Science",
    "STA": "Statistics",
    "MTH": "Mathematics",
    "PHY": "Physics",
    "ICH": "Industrial Chemistry",
    "MCB": "Microbiology",
}

DEFAULT_ASSOCIATIONS = {
    "STA": "National Association of Statistics Students of Nigeria (NASSON)",
    "MCB": "National Association of Microbiology Students",
    "CSC": "National Association of Computing Students (NACOS)",
    "MTH": "National Association of Mathematics Students",
    "PHY": "National Association of Physics Students",
    "ICH": "Industrial Chemistry Students' Association",
}

DEPARTMENTS = DEFAULT_DEPARTMENTS

MIN_LEVEL = 100
MAX_LEVEL = 500

LEVEL_CHOICES = [(lvl, f"{lvl} Level") for lvl in range(MIN_LEVEL, MAX_LEVEL + 1, 100)]


def department_name(code):
    return DEPARTMENTS.get(code, code)


def session_start_year(today=None):
    import datetime

    today = today or datetime.date.today()
    return today.year if today.month >= 8 else today.year - 1


def session_label(start_year=None):
    start = start_year or session_start_year()
    return f"{start}/{str(start + 1)[2:]}"
