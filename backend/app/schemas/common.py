"""Field rules shared by several request models."""

# The Tafel session id the browser makes once per page load (``tafel-<ms>-<random>``).
TAFEL_SESSION_ID_PATTERN = r"^[A-Za-z0-9_-]{1,80}$"
