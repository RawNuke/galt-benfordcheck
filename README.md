# benfordcheck

<!--
Author: RawNuke
Copyright (c) 2026 RawNuke. All rights reserved.
-->

A zero-dependency command line tool. It screens one numeric CSV column
against Benford's Law and prints a conformance verdict.

Benford's Law says that many natural number sets follow a fixed digit
distribution. About 30 percent of values start with a 1. Only about 5 percent
start with a 9. A strong deviation from this pattern is a first screen for
fabricated or manipulated data.

The tool uses only the Python standard library. It needs no installation.

## What the tool does

The tool reads a CSV file with a header row. It selects one numeric column.
It counts the observed leading digits. It computes these statistics:

- The mean absolute deviation (MAD) between observed and expected
  proportions.
- The chi-square statistic.
- The Nigrini conformance verdict.

The verdict comes from the MAD thresholds below. These thresholds come from
Mark Nigrini's book "Benford's Law: Applications for Forensic Accounting,
Auditing, and Fraud Detection" (2012).

### MAD thresholds for the first digit

| MAD range           | Verdict        |
|---------------------|----------------|
| under 0.006         | close          |
| 0.006 to under 0.012| acceptable     |
| 0.012 to under 0.015| marginal       |
| 0.015 or more       | nonconforming  |

### MAD thresholds for the first two digits

| MAD range            | Verdict        |
|----------------------|----------------|
| under 0.0012         | close          |
| 0.0012 to under 0.0018 | acceptable  |
| 0.0018 to under 0.0022 | marginal    |
| 0.0022 or more       | nonconforming  |

## How to run it

Run the tool from the project folder.

```
python3 -m benfordcheck [OPTIONS] [FILE]
```

`FILE` is a CSV file with a header row. If you omit `FILE`, or you pass `-`,
the tool reads the CSV from standard input.

### Options

| Option              | Meaning                                                       |
|---------------------|---------------------------------------------------------------|
| `-c NAME`           | The column to test. Default: the first column in the header.  |
| `--column NAME`     | The same as `-c`.                                             |
| `--digits {first,first-two}` | The digit mode. Default: `first`.                   |
| `--format {text,json}` | The output format. Default: `text`.                      |
| `-h`, `--help`      | Print usage and exit 0.                                       |

### Exit codes

| Code | Meaning                                                              |
|------|----------------------------------------------------------------------|
| 0    | The data conforms. The MAD verdict is `close` or `acceptable`.       |
| 1    | The data does not conform. The MAD verdict is `marginal` or `nonconforming`. |
| 2    | Usage or input error. For example, a missing column or no usable values. |

## Real example

This file holds 2021 population estimates in millions.

```
country,population_millions
China,1412
India,1380
United States,331
Indonesia,273
Pakistan,220
Brazil,213
Nigeria,211
Bangladesh,165
Russia,146
Mexico,128
Japan,126
Ethiopia,117
Philippines,109
Egypt,102
Vietnam,97
DR Congo,90
Turkey,85
Iran,84
Germany,83
Thailand,70
```

Run the check on the population column.

```
python3 -m benfordcheck -c population_millions data.csv
```

The output shows the verdict line, the summary numbers, and a per-digit
table. The JSON format prints one deterministic JSON object.

```
python3 -m benfordcheck -c population_millions --format json data.csv
```

The JSON object has two keys. The `summary` key holds the statistics. The
`distribution` key holds one entry per digit bucket in ascending digit order.
All floats in JSON are rounded to 6 decimals.

## Parsing rules

- The tool strips surrounding whitespace from each cell.
- A cell must parse with `float()`.
- A value of zero is counted under `skipped_zero`. Benford's Law is
  undefined for zero.
- A negative value uses its absolute value.
- A cell that does not parse is counted under `skipped_nonnumeric`.
- Non-finite values such as `nan` and `inf` are counted under
  `skipped_nonnumeric`.
- Thousands separators, currency symbols, and percent signs are not
  stripped. Such cells are counted under `skipped_nonnumeric`.

## Limits

- The tool tests only the first digit and the first two digits.
- It tests one numeric column per run.
- It reports a screen result. A `nonconforming` verdict is a prompt to
  investigate. It is not proof of fraud.
- When fewer than 100 usable values exist, the tool sets
  `low_sample_warning` to true. The verdict is still reported.

## Tests

The test suite runs with pytest.

```
python3 -m pytest
```

The tests run the real tool as a subprocess. They cover the conforming
dataset, the uniform dataset, expected proportions, observed counts,
negatives and zeros, non-numeric cells, powers of ten, the first-two mode,
column selection, standard input, empty data, the low-sample warning, and
the help text.

## License

MIT. Copyright (c) 2026 RawNuke. All rights reserved.
