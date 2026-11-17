"""Admin roles. The people on the team do not all need the same power.

* `viewer`    reads the dashboards: metrics, costs, run health, errors, accuracy.
* `reviewer`  a viewer who may also change what the reviews decide: rate a report, approve a registry item,
              mark a rating, report an error.
* `owner`     a reviewer who may also start re-analyses and see the whole thing.

`ADVISORAI_ADMIN_USER_IDS` (the original list) are owners, so nothing changes for an existing deployment.
`ADVISORAI_ADMIN_ROLES` adds people with a lower role: `uuid:viewer,uuid:reviewer`. A user named in
both gets the
higher role. Anyone else is not an administrator at all and gets the same 404 as a route that does not
exist."""

import uuid
from typing import Literal

Role = Literal["viewer", "reviewer", "owner"]
LEVEL: dict[str, int] = {"viewer": 1, "reviewer": 2, "owner": 3}


def parse_roles(value: str) -> dict[uuid.UUID, Role]:
    """`uuid:role,uuid:role` -> mapping. A malformed entry is an error at startup, never a silent owner."""
    out: dict[uuid.UUID, Role] = {}
    for part in (p.strip() for p in value.split(",")):
        if not part:
            continue
        who, _, role = part.partition(":")
        role = role.strip().lower()
        if role not in LEVEL:
            raise ValueError(f"unknown admin role {role!r}; use viewer, reviewer or owner")
        user = uuid.UUID(who.strip())
        if LEVEL[role] > LEVEL.get(out.get(user, ""), 0):
            out[user] = role  # type: ignore[assignment]
    return out


def role_of(owners: list[uuid.UUID], roles: dict[uuid.UUID, Role], user: uuid.UUID) -> Role | None:
    if user in owners:
        return "owner"
    return roles.get(user)


def allowed(owners: list[uuid.UUID], roles: dict[uuid.UUID, Role], user: uuid.UUID, need: Role) -> bool:
    have = role_of(owners, roles, user)
    return have is not None and LEVEL[have] >= LEVEL[need]
