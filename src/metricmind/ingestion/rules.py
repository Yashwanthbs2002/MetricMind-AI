"""Reusable rules that find bad rows in a staging table.

Each function returns a rule: the reason to record, and the SQL condition that finds
the bad rows. In the SQL, "s" is the staging table.
"""

from typing import NamedTuple

FIVE_DIGITS = "^[0-9]{5}$"
STATE_CODE = "^[A-Z]{2}$"
WHOLE_NUMBER = "^[0-9]{1,9}$"
POSITIVE_NUMBER = "^[1-9][0-9]{0,8}$"
MONEY = "^[0-9]{1,8}([.][0-9]{1,2})?$"


class Rule(NamedTuple):
    reason: str
    condition: str


def missing(column: str) -> Rule:
    return Rule(f"{column} is missing", f"s.{column} IS NULL")


def wrong_format(column: str, pattern: str) -> Rule:
    return Rule(f"{column} has a wrong format", f"s.{column} !~ '{pattern}'")


def wrong_date(column: str) -> Rule:
    return Rule(
        f"{column} is not a valid date",
        f"NOT pg_input_is_valid(s.{column}, 'timestamp')",
    )


def not_in_list(column: str, allowed: tuple[str, ...]) -> Rule:
    values = ", ".join(f"'{value}'" for value in allowed)
    return Rule(f"{column} is not a known value", f"s.{column} NOT IN ({values})")


def not_found(column: str, table: str) -> Rule:
    return Rule(
        f"{column} does not exist in {table}",
        f"s.{column} IS NOT NULL AND NOT EXISTS "
        f"(SELECT 1 FROM core.{table} parent WHERE parent.{column} = s.{column})",
    )


def repeated(table: str, *columns: str) -> Rule:
    same_key = " AND ".join(f"earlier.{column} = s.{column}" for column in columns)
    return Rule(
        f"{' + '.join(columns)} repeats an earlier line",
        f"EXISTS (SELECT 1 FROM staging.{table} earlier "
        f"WHERE {same_key} AND earlier.line_number < s.line_number)",
    )
