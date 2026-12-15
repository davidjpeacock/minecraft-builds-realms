"""Declarative combined-site metadata.

A site is not a structure: it names other builds and their relative offsets.
The placement command is always relative to the command origin. A site may
carry a human-readable placement hint, but no absolute world coordinates.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

Pos = tuple[int, int, int]

SITE_NAME_RE = re.compile(r"^[a-z0-9_.-]+$")
MEMBER_NAME_RE = re.compile(r"^[a-z0-9_.-]+(?:/[a-z0-9_.-]+)*$")
FUNCTION_PART_RE = re.compile(r"^[a-z0-9_.-]+$")


class SiteError(ValueError):
    """A site declaration is invalid."""


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _as_pos(value) -> Pos:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise SiteError(f"offset must be three integers, got {value!r}")
    if not all(_is_int(v) for v in value):
        raise SiteError(f"offset must be three integers, got {value!r}")
    return (int(value[0]), int(value[1]), int(value[2]))


def _display_name(value: str) -> str:
    return re.sub(r"[_\-.]+", " ", value).strip().title()


@dataclass(frozen=True)
class SiteMember:
    build: str
    offset: Pos = (0, 0, 0)
    label: str | None = None


class Site:
    """A named composition of build structures at relative offsets."""

    def __init__(
        self,
        name: str,
        *,
        label: str | None = None,
        placement_hint: str | None = None,
        members: Iterable[SiteMember | tuple[str, tuple[int, int, int]]] = (),
        function: str | None = None,
    ) -> None:
        if not isinstance(name, str) or not SITE_NAME_RE.fullmatch(name):
            raise SiteError(
                f"site name {name!r} must use lowercase letters, numbers, "
                "'_', '-' or '.'"
            )
        self.name = name
        if label is None:
            label = f"{_display_name(name)} site"
        if not isinstance(label, str) or not label.strip():
            raise SiteError("site label must be a non-empty string")
        self.label = label.strip()
        if placement_hint is not None:
            if not isinstance(placement_hint, str) or not placement_hint.strip():
                raise SiteError("placement_hint must be a non-empty string or None")
            if "\n" in placement_hint or "\r" in placement_hint:
                raise SiteError("placement_hint must be a single line")
            placement_hint = placement_hint.strip()
        self.placement_hint = placement_hint
        if function is None:
            function = f"{name}/place"
        if not isinstance(function, str) or not function:
            raise SiteError("site function must be a non-empty string")
        if any(
            not FUNCTION_PART_RE.fullmatch(part)
            for part in function.split("/")
            if part
        ):
            raise SiteError(f"invalid site function path {function!r}")
        self.function = function.strip("/")
        self._members = tuple(self._normalise_member(m) for m in members)
        if not self._members:
            raise SiteError("a site needs at least one member")
        self.validate()

    @staticmethod
    def _normalise_member(value) -> SiteMember:
        if isinstance(value, SiteMember):
            member = value
        elif isinstance(value, (list, tuple)) and len(value) == 2:
            member = SiteMember(value[0], value[1])
        elif isinstance(value, (list, tuple)) and len(value) == 3:
            member = SiteMember(value[0], value[1], value[2])
        else:
            raise SiteError(
                "site members must be (build, offset) or (build, offset, label)"
            )
        if (
            not isinstance(member.build, str)
            or not MEMBER_NAME_RE.fullmatch(member.build)
            or any(part in {".", ".."} for part in member.build.split("/"))
        ):
            raise SiteError(f"invalid member build name {member.build!r}")
        offset = _as_pos(member.offset)
        if member.label is not None:
            if not isinstance(member.label, str) or not member.label.strip():
                raise SiteError("member label must be a non-empty string or None")
            if any(ch in member.label for ch in "\r\n|"):
                raise SiteError(
                    f"member label may not contain newlines or '|': "
                    f"{member.label!r}"
                )
        return SiteMember(member.build, offset, member.label)

    def validate(self) -> None:
        if not self._members:
            raise SiteError("a site needs at least one member")
        for member in self._members:
            _as_pos(member.offset)
        if not self.function or any(
            not FUNCTION_PART_RE.fullmatch(part)
            for part in self.function.split("/")
        ):
            raise SiteError(f"invalid site function path {self.function!r}")

    @property
    def members(self) -> tuple[tuple[str, Pos], ...]:
        return tuple((member.build, member.offset) for member in self._members)

    @property
    def member_specs(self) -> tuple[SiteMember, ...]:
        return self._members

    def commands(self) -> list[str]:
        def offset(value: int) -> str:
            return "" if value == 0 else str(value)

        return [
            "place template builds:"
            f"{member.build} ~{offset(member.offset[0])} "
            f"~{offset(member.offset[1])} ~{offset(member.offset[2])}"
            for member in self._members
        ]

    def suggest(self) -> str:
        return (
            "execute positioned ~ ~ ~ run function "
            f"builds:{self.function}"
        )
