# Polish Economy in Numbers (GUS)

Every month Statistics Poland (GUS) publishes the **Statistical Bulletin**: dozens of Excel tables about the
Polish economy. They are made for reading, not for analysis: wide sheets, merged header cells, footnote columns,
two languages in one cell and dots instead of missing values.

This project turns three of those Excel files into one clean dataset of **49 time series since 2010**
(prices, wages, labour market, industry, retail, foreign trade, GDP, consumer sentiment) and keeps it up to date
automatically.

**Tools:** Excel (source) · Python / pandas (reshaping) · SQL / DuckDB (reports) · Power BI (dashboard) · GitHub Actions (monthly update)

## What the data shows

Findings from the October 2026 bulletin. The files in `data/` update by themselves, so the newest numbers there can differ from this table.

| Topic | Finding |
|---|---|
| Inflation | Peaked at **18.4% in February 2023**, after **28 months of deflation** in 2014–2016 |
| Interest rates | The NBP raised its reference rate from **0.1% to 6.75% in one year** (Oct 2021 → Sep 2022) |
| Wages | The average wage in 2025 was **2.6 times as high as** in 2010, but only **+52% in real terms** |
| Wages vs inflation | Real wages **fell for 10 months in a row** (Aug 2022 – May 2023, worst −5.2% in Dec 2022); purchasing power of 2021 came back only in 2024 |
| Labour market | Unemployment fell from **14.4% (2013)** to a record **4.9% (June 2024)**; now slowly rising again |
| Retail | Over the last 12 months the fastest real growth was in **furniture and electronics (+10.6%)**; food is flat (+0.5%) |
| GDP | The deepest fall was **Q2 2020 (−7.7%, COVID)**; only 7 of 66 quarters were below zero and average growth before 2020 was 3.8% |
| Energy | Hard coal production fell **44%** since 2010 (76.6 → 43.0 million tonnes) |

Details and charts: [`notebooks/economy_analysis.ipynb`](notebooks/economy_analysis.ipynb).

![Inflation and interest rates](notebooks/figures/01_inflation_and_rates.png)
![Wages nominal vs real](notebooks/figures/02_wages_nominal_vs_real.png)

## How it works

```
GUS website ──> 3 Excel files ──> update_data.py (pandas) ──> data/indicators.csv ──> sql/*.sql (DuckDB) ──> data/reports/*.csv ──> Power BI
                                                                                                         └─> data/site/*.json ──> portfolio website
```

1. **Find the newest bulletin.** `update_data.py` reads the GUS page and finds the latest issue.
2. **Download three tables:** table 1 (main indicators, 134 series), table 54 (retail sales by type of shop)
   and table 61 (consumer confidence).
3. **Reshape.** Each sheet has column numbers in one row, merged header cells below it and periods
   (`2026 M10`, `2026 Q2`) in the first column. The script turns it into a long table:
   `series_id, period, date, value`.
4. **Check before saving.** [`series.csv`](series.csv) lists the 49 series we use: table, column number, English
   name and a piece of the expected Polish header. If GUS moves or renames a column, the run stops instead of
   loading wrong numbers.
5. **SQL reports** ([`sql/`](sql)): latest values, yearly summary, wages vs prices, retail categories.
6. **GitHub Actions** runs every Monday. If there is no new bulletin, it stops after a few seconds.

## Choosing the tables

The bulletin has 63 tables. I compared the structure of the same tables across bulletins from 2025 and 2026 and
picked the ones that did **not** change:

- Tables 1, 54 and 61 have the same columns and headers in all the bulletins I checked
  (January 2025, October 2025, April 2026, October 2026); the same script reads every one of them.
- Table 33 (producer prices) was rejected: its headers were rewritten in October 2026.
- Table 40 (consumer prices) was rejected: GUS changed its groups in 2026.

The sheet names did change (`Miesięczne` → `Miesieczne` → `Miesieczne_Monthly`), so the script finds the
monthly sheet by the start of its name.

## Data-quality notes

- **GUS revises old numbers.** Comparing the April and October 2026 bulletins, **77 of 9,062 values changed**,
  mostly foreign trade (exports, imports) and pensions. Every update writes such changes to
  [`data/revisions_log.csv`](data/revisions_log.csv); the first automatic one (November 2026) logged 35 of them.
- **Missing values are dots.** `"."` means "no data yet"; the script skips them.
- **Indices, not levels.** Many series are published as *same period last year = 100*. The SQL and Power BI
  measures turn them into % change (value − 100).
- **Cross-check.** The real wage growth I calculate in SQL from nominal wages and CPI matches the number
  published by GUS (largest difference 0.4 percentage points, which is rounding).

## SQL

| File | What it answers |
|---|---|
| [`01_latest_values.sql`](sql/01_latest_values.sql) | Latest value of every series vs one year earlier (window function `ROW_NUMBER`) |
| [`02_yearly_summary.sql`](sql/02_yearly_summary.sql) | Yearly average, min and max; only complete years (`HAVING`) |
| [`03_wages_vs_prices.sql`](sql/03_wages_vs_prices.sql) | Builds a price level from monthly CPI (`EXP(SUM(LN(x)))` running product) and the wage in 2010 prices |
| [`04_retail_categories.sql`](sql/04_retail_categories.sql) | Real retail sales growth by type of shop, ranked (`RANK`) |

## Power BI

The report is in [`powerbi/`](powerbi) as a Power BI Project (PBIP). It reads the CSV files directly from this
repository, so a refresh always shows the newest bulletin. Pages: **Overview**, **Wages & Prices**,
**Indicator Explorer** (any of the 49 series), **Retail & Sentiment**.

## Run it yourself

```bash
pip install -r requirements.txt
python update_data.py --force
```

## Files

```
update_data.py        the whole pipeline (download, reshape, check, SQL, export)
series.csv            the 49 series: where they are in the Excel files and what they mean
requirements.txt      exact versions of the libraries used by the automatic run
sql/                  SQL reports (DuckDB)
data/indicators.csv   the clean dataset (long format)
data/reports/         results of the SQL reports
data/site/            small JSON files for my portfolio website
notebooks/            analysis with pandas and matplotlib
powerbi/              Power BI project
```

Source: [GUS, Statistical Bulletin](https://stat.gov.pl/obszary-tematyczne/inne-opracowania/informacje-o-sytuacji-spoleczno-gospodarczej/).

## License

Code (Python, SQL, notebooks and the Power BI project): [MIT License](LICENSE), © 2026 Jan Kuraś.

Data in `data/` is not covered by the MIT License. Source: Statistics Poland (GUS), Statistical Bulletin. The number of the bulletin, its address
and the time of the download are in [`data/metadata.json`](data/metadata.json). The data was processed: the Excel tables were reshaped, and the reports
in `data/reports/` are my own calculations. GUS is not responsible for the results of this processing. If you use the data, follow the
[GUS rules for reuse](https://bip.stat.gov.pl/kontakt/ponowne-wykorzystywanie-informacji-sektora-publicznego/) (in Polish): name the source and the dates, and say that the data was processed.

This is portfolio work, not financial or investment advice. It is not connected with or endorsed by GUS.
