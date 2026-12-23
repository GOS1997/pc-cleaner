"""Picks the category rules for this OS (Windows or macOS)."""
from .safety import IS_MAC

if IS_MAC:
    from .rules_mac import CATEGORIES, EXTRAS, FINDERS  # noqa: F401
    from .leftovers_mac import MIN_SIZE, find_leftovers  # noqa: F401
else:
    from .rules_windows import CATEGORIES, EXTRAS, FINDERS  # noqa: F401
    from .leftovers import MIN_SIZE, find_leftovers  # noqa: F401
