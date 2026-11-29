"""Bausteine: the German chunks taught as bricks, grouped into sets.

A set has one communicative job, one level and one exam part. Frozen like all content.
"""

from app.content.bausteine import b1_alltag, b1_planen, b2_loesungen, b2_meinung
from app.core.immutable import freeze

SETS = freeze([b1_planen.SET, b1_alltag.SET, b2_meinung.SET, b2_loesungen.SET])
CHUNKS = freeze({chunk["id"]: chunk for brick_set in SETS for chunk in brick_set["chunks"]})
