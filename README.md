# Personal Finance Tracker

A small, dependency-free starter for a personal finance tracker that helps you:

- define savings goals with target amounts, deadlines, and priorities;
- record monthly income and expenses;
- see goal progress;
- flag months where spending is too high or the savings rate is low;
- get a suggested monthly savings amount based on your goals and recent surplus.

This is the first scaffold. The current version is a command-line app using Python's standard library. A web or mobile UI can be added later without changing the data model.

## Requirements

- Python 3.10 or newer

## Quick start

From this folder:

```bash
python3 finance_tracker.py goal add "Emergency fund" 100000 --saved 20000 --deadline 2027-12-31 --priority 1
python3 finance_tracker.py goal add "New laptop" 120000 --deadline 2027-06-30 --priority 2
python3 finance_tracker.py month add 2026-09 85000 81000
python3 finance_tracker.py month add 2026-10 85000 73000
python3 finance_tracker.py month add 2026-11 90000 95000
python3 finance_tracker.py status
```

Example output:

```text
Personal finance status
=======================
Months recorded: 3
Average monthly income: 86,666.67
Average monthly surplus: 3,666.67
Average savings rate: 4.2%
Bad months:
  - 2026-09: savings rate below 10%
  - 2026-11: expenses exceeded income

Goals:
  - Emergency fund: 20,000.00 / 100,000.00 (20.0%)
    Deadline: 2027-12-31 | Needed per month: 6,666.67
  - New laptop: 0.00 / 120,000.00 (0.0%)
    Deadline: 2027-06-30 | Needed per month: 20,000.00

Suggested monthly savings: 26,666.67
Warning: your current average surplus is 3,666.67 below that target.
```

## Commands

| Command | Purpose |
|---|---|
| `goal add NAME TARGET [--saved AMOUNT] [--deadline YYYY-MM-DD] [--priority N]` | Create a savings goal. |
| `goal list` | List goals and progress. |
| `month add YYYY-MM INCOME EXPENSES` | Add or replace one month's figures. |
| `month list` | List recorded months. |
| `status` | Show goals, savings rate, bad months, and a savings suggestion. |
| `suggest` | Show only the suggested monthly savings amount. |

Use a different data file with the global option:

```bash
python3 finance_tracker.py --data ./demo-finances.json status
```

By default, data is stored in `~/.personal_finance_tracker.json`. Amounts are currency-neutral decimals so the app can be used with any currency.

## How the suggestions work

- The average savings rate is `(income - expenses) / income` across recorded months.
- A month is flagged if expenses exceed income or the savings rate is below 10%.
- Each goal's required monthly contribution is the remaining amount divided by the approximate months left.
- The suggested monthly savings amount is the larger of:
  - the total monthly amount required by all goals, and
  - 20% of average monthly income.
- If the current average surplus is below the suggestion, the status output shows the gap.

These are planning heuristics, not personalised financial advice.

## Roadmap

- Add budgets and recurring expenses.
- Add CSV/JSON import and export.
- Add a local web UI.
- Add automated tests for the calculation rules.
- Add category-level spending insights and goal forecasting.

## Project files

- `finance_tracker.py` — CLI, JSON persistence, goal and month calculations.
- `README.md` — product description and usage.
- `LICENSE` — MIT license.

No real personal or financial data is included.

## License

This project is released under the MIT License. See [LICENSE](LICENSE).
