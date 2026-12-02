#!/usr/bin/env python3
"""A small, dependency-free personal finance tracker CLI.

Data is stored as JSON so the project can grow into a web or mobile app later.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

DEFAULT_DATA_FILE = Path(
    os.environ.get(
        "FINANCE_TRACKER_DATA",
        str(Path.home() / ".personal_finance_tracker.json"),
    )
)
MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
SAVINGS_RATE_FLOOR = Decimal("0.10")
DEFAULT_SAVINGS_RATE = Decimal("0.20")


def parse_money(value: str, field: str = "amount") -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"invalid {field}: {value!r}") from exc
    if not amount.is_finite():
        raise ValueError(f"invalid {field}: {value!r}")
    return amount.quantize(Decimal("0.01"))


def parse_deadline(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ValueError("deadline must be a valid date in YYYY-MM-DD format") from exc


def format_money(value: Decimal) -> str:
    return f"{value:,.2f}"


def format_percent(value: Decimal) -> str:
    return f"{value * 100:.1f}%"


@dataclass
class Goal:
    name: str
    target: Decimal
    saved: Decimal = Decimal("0.00")
    deadline: str | None = None
    priority: int = 1

    @property
    def remaining(self) -> Decimal:
        return max(self.target - self.saved, Decimal("0.00"))

    @property
    def progress(self) -> Decimal:
        if self.target <= 0:
            return Decimal("0.00")
        return min(self.saved / self.target, Decimal("1.00"))

    def months_left(self, today: date | None = None) -> int | None:
        if not self.deadline:
            return None
        days = (date.fromisoformat(self.deadline) - (today or date.today())).days
        return max(1, (days + 29) // 30)

    def required_monthly(self, today: date | None = None) -> Decimal:
        if self.remaining <= 0:
            return Decimal("0.00")
        months = self.months_left(today)
        if months is None:
            return (self.remaining / Decimal("12")).quantize(Decimal("0.01"))
        return (self.remaining / Decimal(months)).quantize(Decimal("0.01"))

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "target": str(self.target),
            "saved": str(self.saved),
            "deadline": self.deadline,
            "priority": self.priority,
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "Goal":
        name = str(raw.get("name", "")).strip()
        if not name:
            raise ValueError("stored goal is missing a name")
        target = parse_money(raw.get("target", "0"), "goal target")
        saved = parse_money(raw.get("saved", "0"), "saved amount")
        deadline = parse_deadline(raw.get("deadline"))
        priority = int(raw.get("priority", 1))
        return cls(name=name, target=target, saved=saved, deadline=deadline, priority=priority)


@dataclass
class Month:
    month: str
    income: Decimal
    expenses: Decimal

    @property
    def surplus(self) -> Decimal:
        return self.income - self.expenses

    @property
    def savings_rate(self) -> Decimal:
        if self.income <= 0:
            return Decimal("0.00")
        return (self.surplus / self.income).quantize(Decimal("0.0001"))

    def to_dict(self) -> dict:
        return {
            "month": self.month,
            "income": str(self.income),
            "expenses": str(self.expenses),
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "Month":
        month = str(raw.get("month", ""))
        if not MONTH_PATTERN.fullmatch(month):
            raise ValueError(f"stored month is invalid: {month!r}")
        return cls(
            month=month,
            income=parse_money(raw.get("income", "0"), "income"),
            expenses=parse_money(raw.get("expenses", "0"), "expenses"),
        )


def load_data(path: Path) -> tuple[list[Goal], list[Month]]:
    if not path.exists():
        return [], []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"could not read {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError("data file must contain a JSON object")
    goals = [Goal.from_dict(item) for item in raw.get("goals", [])]
    months = [Month.from_dict(item) for item in raw.get("months", [])]
    return goals, months


def save_data(path: Path, goals: list[Goal], months: list[Month]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "goals": [goal.to_dict() for goal in goals],
        "months": [month.to_dict() for month in months],
    }
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def average(values: list[Decimal]) -> Decimal:
    if not values:
        return Decimal("0.00")
    return sum(values, Decimal("0.00")) / Decimal(len(values))


def bad_months(months: list[Month]) -> list[tuple[str, str]]:
    findings = []
    for month in sorted(months, key=lambda item: item.month):
        if month.income == 0 and month.expenses == 0:
            continue
        if month.expenses > month.income:
            findings.append((month.month, "expenses exceeded income"))
        elif month.income > 0 and month.savings_rate < SAVINGS_RATE_FLOOR:
            findings.append((month.month, "savings rate below 10%"))
    return findings


def savings_plan(goals: list[Goal], months: list[Month]) -> dict:
    average_income = average([month.income for month in months])
    average_surplus = average([month.surplus for month in months])
    total_income = sum((month.income for month in months), Decimal("0.00"))
    total_expenses = sum((month.expenses for month in months), Decimal("0.00"))
    savings_rate = (
        ((total_income - total_expenses) / total_income).quantize(Decimal("0.0001"))
        if total_income > 0
        else Decimal("0.00")
    )
    required_total = sum(
        (goal.required_monthly() for goal in goals),
        Decimal("0.00"),
    )
    recommended = max(required_total, average_income * DEFAULT_SAVINGS_RATE)
    return {
        "average_income": average_income,
        "average_surplus": average_surplus,
        "savings_rate": savings_rate,
        "required_total": required_total,
        "recommended": recommended,
        "gap": recommended - average_surplus,
    }


def print_goals(goals: list[Goal]) -> None:
    if not goals:
        print("No goals yet.")
        return
    print("Goals:")
    ordered = sorted(
        goals,
        key=lambda goal: (goal.priority, goal.deadline or "9999-12-31", goal.name.lower()),
    )
    today = date.today()
    for goal in ordered:
        deadline = goal.deadline or "no deadline"
        if goal.deadline and date.fromisoformat(goal.deadline) < today:
            deadline += " (passed)"
        print(
            f"  - {goal.name}: {format_money(goal.saved)} / {format_money(goal.target)} "
            f"({format_percent(goal.progress)})"
        )
        print(
            f"    Deadline: {deadline} | Needed per month: "
            f"{format_money(goal.required_monthly())}"
        )


def print_status(goals: list[Goal], months: list[Month]) -> None:
    plan = savings_plan(goals, months)
    print("Personal finance status")
    print("=======================")
    print(f"Months recorded: {len(months)}")
    if months:
        print(f"Average monthly income: {format_money(plan['average_income'])}")
        print(f"Average monthly surplus: {format_money(plan['average_surplus'])}")
        print(f"Average savings rate: {format_percent(plan['savings_rate'])}")
        findings = bad_months(months)
        if findings:
            print("Bad months:")
            for month, reason in findings:
                print(f"  - {month}: {reason}")
        else:
            print("Bad months: none")
    else:
        print("No monthly figures recorded yet.")

    print()
    print_goals(goals)
    print()
    if plan["recommended"] <= 0:
        print("Add goals or monthly figures to receive a savings suggestion.")
        return
    print(f"Suggested monthly savings: {format_money(plan['recommended'])}")
    if months and plan["gap"] > 0:
        print(
            "Warning: your current average surplus is "
            f"{format_money(plan['gap'])} below that target."
        )
    elif months and plan["gap"] < 0:
        print(
            "You currently have "
            f"{format_money(-plan['gap'])} per month above that target."
        )


def print_suggestion(goals: list[Goal], months: list[Month]) -> None:
    plan = savings_plan(goals, months)
    print("Savings suggestion")
    print("==================")
    print(f"Goal commitments: {format_money(plan['required_total'])} per month")
    print(f"Recommended:      {format_money(plan['recommended'])} per month")
    if months:
        print(f"Current surplus:  {format_money(plan['average_surplus'])} per month")
        if plan["gap"] > 0:
            print(f"Gap:              {format_money(plan['gap'])} per month")
        else:
            print(f"Headroom:         {format_money(-plan['gap'])} per month")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Track savings goals and monthly finances.")
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_DATA_FILE,
        help=f"JSON data file (default: {DEFAULT_DATA_FILE})",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    goal = subparsers.add_parser("goal", help="manage savings goals")
    goal_sub = goal.add_subparsers(dest="goal_command", required=True)
    goal_add = goal_sub.add_parser("add", help="create a goal")
    goal_add.add_argument("name")
    goal_add.add_argument("target")
    goal_add.add_argument("--saved", default="0")
    goal_add.add_argument("--deadline")
    goal_add.add_argument("--priority", type=int, default=1)
    goal_sub.add_parser("list", help="list goals")

    month = subparsers.add_parser("month", help="manage monthly figures")
    month_sub = month.add_subparsers(dest="month_command", required=True)
    month_add = month_sub.add_parser("add", help="add or replace a month")
    month_add.add_argument("month", help="month in YYYY-MM format")
    month_add.add_argument("income")
    month_add.add_argument("expenses")
    month_sub.add_parser("list", help="list recorded months")

    subparsers.add_parser("status", help="show the full finance status")
    subparsers.add_parser("suggest", help="show the monthly savings suggestion")
    return parser


def run(args: argparse.Namespace) -> int:
    goals, months = load_data(args.data)

    if args.command == "goal":
        if args.goal_command == "add":
            name = args.name.strip()
            if not name:
                raise ValueError("goal name must not be empty")
            if any(goal.name.lower() == name.lower() for goal in goals):
                raise ValueError(f"a goal named {name!r} already exists")
            target = parse_money(args.target, "target")
            saved = parse_money(args.saved, "saved amount")
            if target <= 0:
                raise ValueError("goal target must be greater than zero")
            if saved < 0:
                raise ValueError("saved amount must not be negative")
            if args.priority < 1:
                raise ValueError("priority must be 1 or greater")
            goals.append(
                Goal(
                    name=name,
                    target=target,
                    saved=saved,
                    deadline=parse_deadline(args.deadline),
                    priority=args.priority,
                )
            )
            save_data(args.data, goals, months)
            print(f"Added goal: {name}")
        else:
            print_goals(goals)
        return 0

    if args.command == "month":
        if args.month_command == "add":
            if not MONTH_PATTERN.fullmatch(args.month):
                raise ValueError("month must use YYYY-MM format")
            income = parse_money(args.income, "income")
            expenses = parse_money(args.expenses, "expenses")
            if income < 0 or expenses < 0:
                raise ValueError("income and expenses must not be negative")
            replacement = Month(month=args.month, income=income, expenses=expenses)
            months = [month for month in months if month.month != args.month]
            months.append(replacement)
            months.sort(key=lambda month: month.month)
            save_data(args.data, goals, months)
            print(f"Saved month: {args.month}")
        else:
            if not months:
                print("No months recorded yet.")
            else:
                print("Months:")
                for month in sorted(months, key=lambda item: item.month):
                    print(
                        f"  - {month.month}: income {format_money(month.income)}, "
                        f"expenses {format_money(month.expenses)}, "
                        f"surplus {format_money(month.surplus)}"
                    )
        return 0

    if args.command == "status":
        print_status(goals, months)
    elif args.command == "suggest":
        print_suggestion(goals, months)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
