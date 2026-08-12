# Author: RawNuke
# Copyright (c) 2026 RawNuke. All rights reserved.
# The core analysis for the benfordcheck CLI.

"""Benford analysis: value extraction, leading digits, statistics, verdict."""

import math

FIRST_BUCKETS = tuple(range(1, 10))
FIRST_TWO_BUCKETS = tuple(range(10, 100))

DIGITS_OPTIONS = ("first", "first-two")

# Nigrini MAD thresholds: below the first limit is "close", below the second
# is "acceptable", below the third is "marginal", otherwise "nonconforming".
MAD_LIMITS = {
    "first": (0.006, 0.012, 0.015),
    "first-two": (0.0012, 0.0018, 0.0022),
}

VERDICTS = ("close", "acceptable", "marginal", "nonconforming")


def buckets_for(digits):
    """Return the digit buckets for the requested mode."""
    if digits == "first":
        return FIRST_BUCKETS
    return FIRST_TWO_BUCKETS


def leading_digit(value, digits):
    """Return the leading digit or leading two digits of a positive value.

    The value is reduced to its significand s in [1, 10) by the base-10
    exponent, then truncated.
    """
    exponent = math.floor(math.log10(value))
    significand = value / (10 ** exponent)
    if digits == "first":
        return int(significand)
    return int(significand * 10)


def expected_proportion(bucket):
    """Return the Benford expected proportion for one bucket."""
    return math.log10(1.0 + 1.0 / bucket)


def extract_values(cells):
    """Parse raw cells into usable absolute values.

    Returns (values, skipped_nonnumeric, skipped_zero). A cell that does not
    parse as a finite float counts as non-numeric. A value of zero counts as
    zero. Negative values use their absolute value.
    """
    values = []
    skipped_nonnumeric = 0
    skipped_zero = 0
    for cell in cells:
        try:
            number = float(cell.strip())
        except ValueError:
            skipped_nonnumeric += 1
            continue
        if not math.isfinite(number):
            skipped_nonnumeric += 1
            continue
        number = abs(number)
        if number == 0.0:
            skipped_zero += 1
            continue
        values.append(number)
    return values, skipped_nonnumeric, skipped_zero


def mad_verdict(mad, digits):
    """Return the Nigrini MAD verdict for the requested mode."""
    for limit, verdict in zip(MAD_LIMITS[digits], VERDICTS):
        if mad < limit:
            return verdict
    return VERDICTS[-1]


def analyze(values, digits):
    """Compute the Benford statistics for one column of values.

    values must be a non-empty list of positive finite floats.
    Returns a dict with the summary and the per-bucket distribution.
    """
    buckets = buckets_for(digits)
    observed = {bucket: 0 for bucket in buckets}
    for value in values:
        observed[leading_digit(value, digits)] += 1

    n = len(values)
    expected = {bucket: expected_proportion(bucket) for bucket in buckets}
    distribution = []
    mad_terms = []
    chi_square = 0.0
    for bucket in buckets:
        count = observed[bucket]
        observed_proportion = count / n
        expected_value = expected[bucket]
        mad_terms.append(abs(observed_proportion - expected_value))
        expected_count = expected_value * n
        chi_square += (count - expected_count) ** 2 / expected_count
        distribution.append(
            {
                "digit": bucket,
                "observed_count": count,
                "observed_proportion": observed_proportion,
                "expected_proportion": expected_value,
                "difference": observed_proportion - expected_value,
            }
        )

    mad = sum(mad_terms) / len(buckets)
    return {
        "summary": {
            "n_used": n,
            "mad": mad,
            "mad_verdict": mad_verdict(mad, digits),
            "chi_square": chi_square,
            "degrees_of_freedom": len(buckets) - 1,
        },
        "distribution": distribution,
    }
