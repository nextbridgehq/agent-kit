from dataclasses import dataclass


@dataclass
class User:
    id: int
    tenant_id: int
    role: str


@dataclass
class Document:
    id: int
    tenant_id: int


def can_read(user, doc):
    return user.role in ("admin", "reader")
