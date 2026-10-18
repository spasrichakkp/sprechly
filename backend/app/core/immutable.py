"""Deep-frozen constants for static content.

Teaching content (exam topics, scenarios, prompts, languages) is module-level data
that every request reads; freezing it means no request can change it for the next one.
``freeze`` turns dicts into read-only mappings and lists into tuples, recursively;
``thaw`` gives back plain dicts and lists (for ``json.dumps``, which rejects mappings).
FastAPI and Pydantic serialize frozen values directly.
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any


def freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({key: freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(freeze(item) for item in value)
    if isinstance(value, set):
        return frozenset(freeze(item) for item in value)
    return value


def thaw(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: thaw(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [thaw(item) for item in value]
    if isinstance(value, frozenset):
        return [thaw(item) for item in value]
    return value
