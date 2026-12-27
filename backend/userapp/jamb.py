import re

from rest_framework.exceptions import ValidationError

JAMB_PATTERN = r"^\d{12}[A-Z]{2}$"
JAMB_RE = re.compile(JAMB_PATTERN)
JAMB_ALLOWED_LEVELS = (100, 200)


def normalize_jamb(value):
    return re.sub(r"[\s\-]+", "", (value or "")).upper()


def validate_jamb(raw_value):
    value = normalize_jamb(raw_value)
    if not JAMB_RE.match(value):
        raise ValidationError(
            {
                "jamb_number": (
                    "Invalid JAMB registration number. Expected 12 digits followed by "
                    "2 letters (e.g. 202612345678AB)."
                )
            }
        )
    return value
