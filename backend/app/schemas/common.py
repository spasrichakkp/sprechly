"""Field rules shared by several request models."""

# The Tafel session id the browser makes once per page load (``tafel-<ms>-<random>``).
TAFEL_SESSION_ID_PATTERN = r"^[A-Za-z0-9_-]{1,80}$"
# A full oral exam's id, also made by the browser (``oral-<ms>-<random>``).
ORAL_EXAM_ID_PATTERN = r"^[A-Za-z0-9_-]{1,80}$"
