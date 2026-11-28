"""add mihomet subscription user-agent rule

Mihomet is an Android Clash.Meta (mihomo) client that identifies itself with a
``Mihomet/<version>`` User-Agent.  Without an explicit rule it matches the
final ``.*`` catch-all and receives the base64 links format instead of the
mihomo YAML profile.

Revision ID: f3a91c2d7e40
Revises: 57eba0a293f2
Create Date: 2026-11-09 00:00:00.000000

"""

import json

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "f3a91c2d7e40"
down_revision = "57eba0a293f2"
branch_labels = None
depends_on = None

PATTERN = "^[Mm]ihomet"
RESULT = "clash-meta"


def _settings_table() -> sa.Table:
    return sa.table(
        "settings",
        sa.column("id", sa.Integer),
        sa.column("subscription", sa.JSON),
    )


def _subscription(value) -> dict:
    if isinstance(value, str):
        return json.loads(value)
    return dict(value or {})


def upgrade() -> None:
    bind = op.get_bind()
    table = _settings_table()
    for row in bind.execute(sa.select(table.c.id, table.c.subscription)):
        subscription = _subscription(row.subscription)
        rules = list(subscription.get("rules") or [])
        if any(rule.get("pattern") == PATTERN for rule in rules):
            continue
        # keep the catch-all rule last
        index = next(
            (
                i
                for i, rule in enumerate(rules)
                if rule.get("pattern") == ".*"
            ),
            len(rules),
        )
        rules.insert(index, {"pattern": PATTERN, "result": RESULT})
        subscription["rules"] = rules
        bind.execute(
            table.update()
            .where(table.c.id == row.id)
            .values(subscription=subscription)
        )


def downgrade() -> None:
    bind = op.get_bind()
    table = _settings_table()
    for row in bind.execute(sa.select(table.c.id, table.c.subscription)):
        subscription = _subscription(row.subscription)
        rules = list(subscription.get("rules") or [])
        filtered = [rule for rule in rules if rule.get("pattern") != PATTERN]
        if len(filtered) == len(rules):
            continue
        subscription["rules"] = filtered
        bind.execute(
            table.update()
            .where(table.c.id == row.id)
            .values(subscription=subscription)
        )
