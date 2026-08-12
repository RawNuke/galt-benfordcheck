# Author: RawNuke
# Copyright (c) 2026 RawNuke. All rights reserved.
# The test suite for the benfordcheck CLI.

import csv
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXIT_CONFORM = 0
EXIT_NONCONFORM = 1
EXIT_ERROR = 2

EXPECTED_COUNTS = [round(1000 * math.log10(1 + 1.0 / d)) for d in range(1, 10)]


def run_cli(args, stdin_text=None, csv_path=None):
    command = [sys.executable, "-m", "benfordcheck"] + args
    if csv_path is not None:
        command.append(str(csv_path))
    result = subprocess.run(
        command,
        cwd=str(ROOT),
        input=stdin_text,
        text=True,
        capture_output=True,
        check=False,
    )
    return result


def write_csv(tmp_path, header, rows):
    path = tmp_path / "data.csv"
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header.split(","))
        writer.writerows(rows)
    return path


def conforming_rows():
    rows = []
    for digit in range(1, 10):
        for _ in range(EXPECTED_COUNTS[digit - 1]):
            rows.append([str(digit)])
    return rows


def test_conforming_dataset_exits_zero(tmp_path):
    path = write_csv(tmp_path, "amount", conforming_rows())
    result = run_cli(["--digits", "first", "--format", "json"], csv_path=path)
    assert result.returncode == EXIT_CONFORM
    data = json.loads(result.stdout)
    assert data["summary"]["mad"] < 0.006
    assert data["summary"]["mad_verdict"] == "close"
    assert data["summary"]["n_used"] == 1000
    assert data["summary"]["mad"] == 0.000101
    assert data["summary"]["chi_square"] == 0.002362


def test_uniform_dataset_is_nonconforming(tmp_path):
    rows = []
    for digit in range(1, 10):
        for _ in range(100):
            rows.append([str(digit)])
    path = write_csv(tmp_path, "amount", rows)
    result = run_cli(["--format", "json"], csv_path=path)
    assert result.returncode == EXIT_NONCONFORM
    data = json.loads(result.stdout)
    assert data["summary"]["mad"] >= 0.015
    assert data["summary"]["mad_verdict"] == "nonconforming"


def test_expected_proportions_first_mode(tmp_path):
    path = write_csv(tmp_path, "amount", conforming_rows())
    result = run_cli(["--format", "json"], csv_path=path)
    assert result.returncode == EXIT_CONFORM
    data = json.loads(result.stdout)
    by_digit = {entry["digit"]: entry for entry in data["distribution"]}
    assert by_digit[1]["expected_proportion"] == 0.30103
    assert by_digit[9]["expected_proportion"] == 0.045757
    assert by_digit[1]["observed_proportion"] == 0.301
    assert by_digit[1]["difference"] == -0.00003


def test_observed_counts(tmp_path):
    rows = [[str(d)] for d in [1, 1, 2, 3, 4, 5, 6, 7, 8, 9]]
    path = write_csv(tmp_path, "amount", rows)
    result = run_cli(["--format", "json"], csv_path=path)
    assert result.returncode == EXIT_NONCONFORM
    data = json.loads(result.stdout)
    by_digit = {entry["digit"]: entry for entry in data["distribution"]}
    assert data["summary"]["n_used"] == 10
    assert by_digit[1]["observed_count"] == 2
    assert by_digit[9]["observed_count"] == 1


def test_negatives_and_zeros(tmp_path):
    path = write_csv(tmp_path, "amount", [["-237"], ["0"], ["4.5"]])
    result = run_cli(["--format", "json"], csv_path=path)
    assert result.returncode == EXIT_NONCONFORM
    data = json.loads(result.stdout)
    by_digit = {entry["digit"]: entry for entry in data["distribution"]}
    assert data["summary"]["n_used"] == 2
    assert data["summary"]["skipped_zero"] == 1
    assert by_digit[2]["observed_count"] == 1
    assert by_digit[4]["observed_count"] == 1


def test_non_numeric_cells_are_skipped(tmp_path):
    path = write_csv(tmp_path, "amount", [["N/A"], ["1,234"], ["5"]])
    result = run_cli(["--format", "json"], csv_path=path)
    assert result.returncode == EXIT_NONCONFORM
    data = json.loads(result.stdout)
    assert data["summary"]["skipped_nonnumeric"] == 2
    assert data["summary"]["n_used"] == 1


def test_powers_of_ten(tmp_path):
    path = write_csv(tmp_path, "amount", [["100"], ["1000"], ["10"]])
    result_first = run_cli(["--digits", "first", "--format", "json"], csv_path=path)
    data_first = json.loads(result_first.stdout)
    by_digit = {entry["digit"]: entry for entry in data_first["distribution"]}
    assert by_digit[1]["observed_count"] == 3
    result_two = run_cli(
        ["--digits", "first-two", "--format", "json"], csv_path=path
    )
    data_two = json.loads(result_two.stdout)
    by_digit_two = {entry["digit"]: entry for entry in data_two["distribution"]}
    assert by_digit_two[10]["observed_count"] == 3


def test_first_two_mode(tmp_path):
    rows = []
    for digits in range(10, 100):
        for _ in range(round(1000 * math.log10(1 + 1.0 / digits))):
            rows.append([str(digits)])
    path = write_csv(tmp_path, "amount", rows)
    result = run_cli(["--digits", "first-two", "--format", "json"], csv_path=path)
    assert result.returncode == EXIT_CONFORM
    data = json.loads(result.stdout)
    distribution = data["distribution"]
    assert len(distribution) == 90
    assert distribution[0]["digit"] == 10
    assert distribution[89]["digit"] == 99
    assert data["summary"]["degrees_of_freedom"] == 89
    assert distribution[0]["expected_proportion"] == 0.041393


def test_column_selection(tmp_path):
    rows = [["101", "5"], ["202", "7"], ["303", "9"]]
    path = write_csv(tmp_path, "id,amount", rows)
    result = run_cli(["-c", "amount", "--format", "json"], csv_path=path)
    data = json.loads(result.stdout)
    assert data["summary"]["column"] == "amount"
    assert data["summary"]["n_used"] == 3
    result_missing = run_cli(["-c", "missing", "--format", "json"], csv_path=path)
    assert result_missing.returncode == EXIT_ERROR
    assert "missing" in result_missing.stderr


def test_default_column_is_first(tmp_path):
    rows = [["101", "5"], ["202", "7"], ["303", "9"]]
    path = write_csv(tmp_path, "id,amount", rows)
    result = run_cli(["--format", "json"], csv_path=path)
    data = json.loads(result.stdout)
    assert data["summary"]["column"] == "id"


def test_stdin_equals_file(tmp_path):
    rows = [["101", "5"], ["202", "7"], ["303", "9"]]
    path = write_csv(tmp_path, "id,amount", rows)
    result_file = run_cli(["-c", "amount", "--format", "json"], csv_path=path)
    stdin_text = path.read_text(encoding="utf-8")
    result_stdin = run_cli(["-c", "amount", "--format", "json", "-"], stdin_text=stdin_text)
    assert result_file.returncode == result_stdin.returncode
    assert json.loads(result_file.stdout) == json.loads(result_stdin.stdout)


def test_no_usable_data_exits_two(tmp_path):
    path = write_csv(tmp_path, "amount", [["0"], ["N/A"], [""]])
    result = run_cli(["--format", "json"], csv_path=path)
    assert result.returncode == EXIT_ERROR
    assert "no usable" in result.stderr.lower()


def test_low_sample_warning(tmp_path):
    rows = []
    for digit in range(1, 10):
        for _ in range(round(50 * math.log10(1 + 1.0 / digit))):
            rows.append([str(digit)])
    path = write_csv(tmp_path, "amount", rows)
    result = run_cli(["--format", "json"], csv_path=path)
    data = json.loads(result.stdout)
    assert data["summary"]["n_used"] < 100
    assert data["summary"]["low_sample_warning"] is True
    assert "mad_verdict" in data["summary"]
    text_result = run_cli([], csv_path=path)
    assert "fewer than 100" in text_result.stdout.lower()


def test_help_lists_modes_and_exit_codes():
    result = run_cli(["--help"])
    assert result.returncode == 0
    assert "first-two" in result.stdout
    assert "exit code" in result.stdout.lower()
    assert "0" in result.stdout
    assert "1" in result.stdout
    assert "2" in result.stdout


def test_json_key_order_is_deterministic(tmp_path):
    path = write_csv(tmp_path, "amount", conforming_rows())
    result = run_cli(["--format", "json"], csv_path=path)
    assert result.returncode == EXIT_CONFORM
    data = json.loads(result.stdout)
    assert list(data.keys()) == ["summary", "distribution"]
    summary_keys = list(data["summary"].keys())
    expected_keys = [
        "column",
        "digits",
        "n_used",
        "skipped_nonnumeric",
        "skipped_zero",
        "mad",
        "mad_verdict",
        "chi_square",
        "degrees_of_freedom",
        "low_sample_warning",
    ]
    assert summary_keys == expected_keys
    assert list(data["distribution"][0].keys()) == [
        "digit",
        "observed_count",
        "observed_proportion",
        "expected_proportion",
        "difference",
    ]
