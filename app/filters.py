"""Translate query-string params into a parameterized SQL WHERE clause."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping


@dataclass
class TradeFilters:
    chamber: str | None = None
    member: str | None = None
    ticker: str | None = None
    type: str | None = None
    date_from: str | None = None
    date_to: str | None = None

    @classmethod
    def from_query(cls, args: Mapping[str, str]) -> "TradeFilters":
        def clean(key: str) -> str | None:
            v = args.get(key)
            if v is None:
                return None
            v = v.strip()
            return v or None

        return cls(
            chamber=clean("chamber"),
            member=clean("member"),
            ticker=clean("ticker"),
            type=clean("type"),
            date_from=clean("date_from"),
            date_to=clean("date_to"),
        )

    def where(self) -> tuple[str, list]:
        clauses: list[str] = []
        params: list = []

        if self.chamber in ("house", "senate"):
            clauses.append("chamber = ?")
            params.append(self.chamber)
        if self.member:
            clauses.append("(representative LIKE ? OR member_slug LIKE ?)")
            like = f"%{self.member}%"
            params.extend([like, like])
        if self.ticker:
            clauses.append("ticker = ?")
            params.append(self.ticker.upper())
        if self.type in ("purchase", "sale", "exchange"):
            clauses.append("type = ?")
            params.append(self.type)
        if self.date_from:
            clauses.append("transaction_date >= ?")
            params.append(self.date_from)
        if self.date_to:
            clauses.append("transaction_date <= ?")
            params.append(self.date_to)

        if not clauses:
            return "1=1", []
        return " AND ".join(clauses), params

    def as_dict(self) -> dict:
        return {
            "chamber": self.chamber or "",
            "member": self.member or "",
            "ticker": self.ticker or "",
            "type": self.type or "",
            "date_from": self.date_from or "",
            "date_to": self.date_to or "",
        }
