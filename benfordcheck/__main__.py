# Author: RawNuke
# Copyright (c) 2026 RawNuke. All rights reserved.
# The command line entry point for benfordcheck.

"""The benfordcheck command line interface."""

import argparse
import csv
import json
import sys

from .analysis import DIGITS_OPTIONS, analyze, extract_values

EXIT_CONFORM = 0
EXIT_NONCONFORM = 1
EXIT_ERROR = 2

LOW_SAMPLE_LIMIT = 100

HELP_TEXT = """\
Screens one numeric CSV column against Benford's Law and prints a verdict.

Digit modes:
  first      leading digit 1..9 (default)
  first-two  leading two digits 10..99

Exit codes:
  0  the data conforms (MAD verdict "close" or "acceptable")
  1  the data does not conform (MAD verdict "marginal" or "nonconforming")
  2  usage or input error
"""


def build_parser():
    parser = argparse.ArgumentParser(
        prog="benfordcheck",
        description="Screens one numeric CSV column against Benford's Law.",
        epilog=HELP_TEXT,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "file",
        nargs="?",
        default="-",
        help="CSV file with a header row. Omit or use '-' to read standard input.",
    )
    parser.add_argument(
        "-c",
        "--column",
        metavar="NAME",
        help="Column to test. Default: the first column in the header.",
    )
    parser.add_argument(
        "--digits",
        choices=DIGITS_OPTIONS,
        default="first",
        help="Digit mode. Default: 'first'.",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format. Default: 'text'.",
    )
    return parser


def read_rows(source):
    """Read all CSV rows from a file path or from standard input."""
    if source == "-":
        reader = csv.reader(sys.stdin)
        return list(reader)
    try:
        with open(source, newline="", encoding="utf-8") as handle:
            reader = csv.reader(handle)
            return list(reader)
    except OSError as error:
        print(f"error: cannot read '{source}': {error}", file=sys.stderr)
        sys.exit(EXIT_ERROR)


def column_cells(rows, column):
    """Return (column_used, cells) for the requested or default column."""
    if not rows:
        print("error: input has no rows", file=sys.stderr)
        sys.exit(EXIT_ERROR)
    header = rows[0]
    if column is None:
        column = header[0]
    if column not in header:
        print(f"error: column '{column}' not found in the header", file=sys.stderr)
        sys.exit(EXIT_ERROR)
    index = header.index(column)
    cells = []
    for row in rows[1:]:
        if index < len(row):
            cells.append(row[index])
    return column, cells


def rounded(result):
    """Round every float in the result to 6 decimals."""
    summary = dict(result["summary"])
    for key in ("mad", "chi_square"):
        summary[key] = round(summary[key], 6)
    distribution = []
    for entry in result["distribution"]:
        item = dict(entry)
        item["observed_proportion"] = round(item["observed_proportion"], 6)
        item["expected_proportion"] = round(item["expected_proportion"], 6)
        item["difference"] = round(item["difference"], 6)
        distribution.append(item)
    return {"summary": summary, "distribution": distribution}


def build_json(column, digits, summary, distribution):
    return {
        "summary": {
            "column": column,
            "digits": digits,
            "n_used": summary["n_used"],
            "skipped_nonnumeric": summary["skipped_nonnumeric"],
            "skipped_zero": summary["skipped_zero"],
            "mad": summary["mad"],
            "mad_verdict": summary["mad_verdict"],
            "chi_square": summary["chi_square"],
            "degrees_of_freedom": summary["degrees_of_freedom"],
            "low_sample_warning": summary["n_used"] < LOW_SAMPLE_LIMIT,
        },
        "distribution": [
            {
                "digit": entry["digit"],
                "observed_count": entry["observed_count"],
                "observed_proportion": entry["observed_proportion"],
                "expected_proportion": entry["expected_proportion"],
                "difference": entry["difference"],
            }
            for entry in distribution
        ],
    }


def print_text(column, digits, summary, distribution):
    print("Benford's Law conformance check")
    print(f"Column: {column}")
    print(f"Digits: {digits}")
    print(f"Values used: {summary['n_used']}")
    print(f"Skipped (non-numeric): {summary['skipped_nonnumeric']}")
    print(f"Skipped (zero): {summary['skipped_zero']}")
    print()
    print(f"MAD: {summary['mad']:.6f}")
    print(f"Verdict: {summary['mad_verdict']}")
    print(
        f"Chi-square: {summary['chi_square']:.6f} "
        f"(degrees of freedom: {summary['degrees_of_freedom']})"
    )
    print()
    print("Digit  Observed  Observed fraction  Expected fraction  Difference")
    for entry in distribution:
        print(
            f"{entry['digit']:<6} {entry['observed_count']:<9} "
            f"{entry['observed_proportion']:.6f}         "
            f"{entry['expected_proportion']:.6f}      {entry['difference']:.6f}"
        )
    if summary["n_used"] < LOW_SAMPLE_LIMIT:
        print()
        print(
            "Warning: fewer than 100 usable values "
            f"({summary['n_used']}). Treat the verdict with caution."
        )


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    rows = read_rows(args.file)
    column, cells = column_cells(rows, args.column)
    values, skipped_nonnumeric, skipped_zero = extract_values(cells)
    if not values:
        print(
            f"error: no usable numeric values in column '{column}'",
            file=sys.stderr,
        )
        sys.exit(EXIT_ERROR)

    result = analyze(values, args.digits)
    result["summary"]["skipped_nonnumeric"] = skipped_nonnumeric
    result["summary"]["skipped_zero"] = skipped_zero
    verdict = result["summary"]["mad_verdict"]
    result = rounded(result)

    if args.format == "json":
        payload = build_json(
            column, args.digits, result["summary"], result["distribution"]
        )
        print(json.dumps(payload))
    else:
        print_text(column, args.digits, result["summary"], result["distribution"])

    if verdict in ("close", "acceptable"):
        sys.exit(EXIT_CONFORM)
    sys.exit(EXIT_NONCONFORM)


if __name__ == "__main__":
    main()
