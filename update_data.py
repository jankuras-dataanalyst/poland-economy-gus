"""
Polish economy in numbers - data update.

Every month GUS (Statistics Poland) publishes the "Statistical Bulletin" with
Excel tables. This script:

  1. finds the newest bulletin on the GUS website,
  2. downloads three Excel tables from it,
  3. turns the wide Excel sheets into one long, tidy table,
  4. checks that the columns still mean what we expect,
  5. runs the SQL queries from the sql/ folder (DuckDB),
  6. saves CSV files for Power BI and JSON files for the website.

Run it with:   python update_data.py
Force a rebuild even if the bulletin did not change:   python update_data.py --force
"""

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd
import requests

LISTING_PAGE = ("https://stat.gov.pl/obszary-tematyczne/inne-opracowania/"
                "informacje-o-sytuacji-spoleczno-gospodarczej/")
GUS_WEBSITE = "https://stat.gov.pl"

# The three bulletin tables we use: table number -> start of the file name.
TABLE_FILES = {
    1: "tabl01_",    # Main indicators (labour market, wages, prices, industry, trade...)
    54: "tabl54_",   # Retail sales by type of business
    61: "tabl61_",   # Consumer confidence survey
}

# Sheet names inside each Excel file start with these words.
# (GUS renamed them a few times, e.g. "Miesięczne" -> "Miesieczne_Monthly", so we only match the start.)
SHEET_NAME_START = {
    "M": "miesi",   # monthly
    "Q": "kwart",   # quarterly
}

FOLDER = Path(__file__).parent
RAW_FOLDER = FOLDER / "data" / "raw"
OUTPUT_FOLDER = FOLDER / "data"
REPORTS_FOLDER = FOLDER / "data" / "reports"
SITE_FOLDER = FOLDER / "data" / "site"
SQL_FOLDER = FOLDER / "sql"

HEADERS = {"User-Agent": "Mozilla/5.0 (portfolio data project)"}


# ---------------------------------------------------------------------------
# 1. Find the newest bulletin
# ---------------------------------------------------------------------------

def find_latest_bulletin():
    """Return (year, month, page_url) of the newest Statistical Bulletin."""
    page = requests.get(LISTING_PAGE, headers=HEADERS, timeout=60)
    page.raise_for_status()

    # Links look like: .../biuletyn-statystyczny-nr-102026,4,179.html  (= No 10/2026)
    pattern = r"biuletyn-statystyczny-nr-(\d{1,2})(\d{4}),4,(\d+)\.html"
    found = []
    for month, year, page_id in re.findall(pattern, page.text):
        url = LISTING_PAGE + "biuletyn-statystyczny-nr-" + month + year + ",4," + page_id + ".html"
        found.append((int(year), int(month), url))

    if not found:
        raise RuntimeError("No bulletin link found on the GUS page - the page layout may have changed.")

    found.sort()
    return found[-1]


# ---------------------------------------------------------------------------
# 2. Download the Excel tables
# ---------------------------------------------------------------------------

def download_tables(bulletin_url):
    """Download our three tables from the bulletin page into data/raw/."""
    page = requests.get(bulletin_url, headers=HEADERS, timeout=60)
    page.raise_for_status()

    RAW_FOLDER.mkdir(parents=True, exist_ok=True)
    files = {}
    for table_number, file_start in TABLE_FILES.items():
        links = re.findall(r'href="(/download/[^"]*/' + file_start + r'[^"]*\.xlsx)"', page.text)
        if not links:
            raise RuntimeError("Table " + str(table_number) + " was not found in the bulletin.")

        response = requests.get(GUS_WEBSITE + links[0], headers=HEADERS, timeout=120)
        response.raise_for_status()

        path = RAW_FOLDER / ("table_" + str(table_number) + ".xlsx")
        path.write_bytes(response.content)
        files[table_number] = path
        print("  downloaded table", table_number, "(" + str(len(response.content) // 1024) + " KB)")
    return files


# ---------------------------------------------------------------------------
# 3. Read one Excel sheet into a long table
# ---------------------------------------------------------------------------

def clean_text(value):
    """Turn a header cell into one line of lower-case text."""
    if pd.isna(value):
        return ""
    return " ".join(str(value).split()).lower()


def period_to_date(period):
    """'2026 M10' -> 2026-10-01,  '2026 Q3' -> 2026-07-01."""
    year = int(period[:4])
    if period[5] == "M":
        month = int(period[6:8])
    else:
        quarter = int(period[6])
        month = quarter * 3 - 2
    return pd.Timestamp(year=year, month=month, day=1)


def find_sheet(path, frequency):
    """Return the name of the monthly or quarterly sheet in an Excel file."""
    sheet_names = pd.ExcelFile(path).sheet_names
    for name in sheet_names:
        if name.lower().startswith(SHEET_NAME_START[frequency]) and "hist" not in name.lower():
            return name
    raise RuntimeError("No " + frequency + " sheet in " + path.name + ". Sheets: " + str(sheet_names))


def read_sheet(path, sheet_name):
    """
    The GUS sheets look like this:

                 | 1          | 2           | 3  ...   <- column numbers
                 | Population | Employment  |    ...   <- header rows
                 | ...        | ...         |    ...
        2010 M01 | 38 000     | 5 301       |    ...   <- data
        2010 M02 | ...

    We return:
      values  - one row per (column number, period) with the value
      headers - one row per column number with its full header text and its unit
    """
    sheet = pd.read_excel(path, sheet_name=sheet_name, header=None)

    # find the row with the column numbers (the first numbers in it are 1, 2, 3)
    number_row = None
    for row in range(min(15, len(sheet))):
        numbers = pd.to_numeric(sheet.iloc[row], errors="coerce").dropna().tolist()
        if numbers[:3] == [1, 2, 3]:
            number_row = row
            break
    if number_row is None:
        raise RuntimeError("Could not find the column numbers in " + path.name + " / " + sheet_name)

    # find the first data row (the first cell looks like "2010 M01" or "2010 Q1")
    first_data_row = None
    for row in range(number_row + 1, len(sheet)):
        if re.match(r"^\d{4} [MQ]\d{1,2}$", clean_text(sheet.iat[row, 0]).upper()):
            first_data_row = row
            break

    # Header rows are merged cells in Excel: the text is only in the first cell of the group,
    # so we fill every header row to the right.
    filled_header_rows = []
    for row in range(number_row + 1, first_data_row):
        filled_header_rows.append(sheet.iloc[row].ffill())

    header_rows = []
    value_rows = []
    for col in range(1, sheet.shape[1]):
        column_number = pd.to_numeric(sheet.iat[number_row, col], errors="coerce")
        if pd.isna(column_number):
            continue  # columns without a number hold footnote marks, not data

        column_number = int(column_number)
        header_parts = []
        for header_row in filled_header_rows:
            header_parts.append(clean_text(header_row[col]))
        header_rows.append({
            "column": column_number,
            "header": " | ".join(header_parts),
            "unit": header_parts[-1],  # the last header row holds the unit or the index base (A, B, ...)
        })

        for row in range(first_data_row, len(sheet)):
            period = clean_text(sheet.iat[row, 0]).upper()
            if not re.match(r"^\d{4} [MQ]\d{1,2}$", period):
                continue
            value = pd.to_numeric(sheet.iat[row, col], errors="coerce")  # "." means no data -> NaN
            if pd.isna(value):
                continue
            value_rows.append({"column": column_number, "period": period, "value": float(value)})

    return pd.DataFrame(value_rows), pd.DataFrame(header_rows)


# ---------------------------------------------------------------------------
# 4. Pick our series and check them
# ---------------------------------------------------------------------------

def build_indicators(files, series):
    """Return one long table: series_id, period, date, value."""
    all_parts = []
    problems = []

    for table_number in TABLE_FILES:
        for frequency in ["M", "Q"]:
            wanted = series[(series["table"] == table_number) & (series["frequency"] == frequency)]
            if wanted.empty:
                continue

            sheet_name = find_sheet(files[table_number], frequency)
            values, headers = read_sheet(files[table_number], sheet_name)

            for _, s in wanted.iterrows():
                header = headers[headers["column"] == s["column"]]

                # Check: the column must still have the same title and unit as when we chose it.
                if header.empty:
                    problems.append(s["series_id"] + ": column " + str(s["column"]) + " is missing")
                    continue
                header_text = header["header"].iloc[0]
                unit = header["unit"].iloc[0]
                if s["check_title"] not in header_text:
                    problems.append(s["series_id"] + ": expected '" + s["check_title"] + "' in header '" + header_text + "'")
                if not unit.startswith(s["check_unit"]):
                    problems.append(s["series_id"] + ": expected unit '" + s["check_unit"] + "', found '" + unit + "'")

                part = values[values["column"] == s["column"]].copy()
                part["series_id"] = s["series_id"]
                all_parts.append(part)

    if problems:
        print("\nThe bulletin layout has changed. Nothing was saved. Problems:")
        for problem in problems:
            print("  -", problem)
        sys.exit(1)

    data = pd.concat(all_parts, ignore_index=True)
    data["date"] = data["period"].apply(period_to_date)
    data = data[["series_id", "period", "date", "value"]]
    data = data.sort_values(["series_id", "date"]).reset_index(drop=True)
    return data


def check_data(data, series):
    """Simple sanity checks before saving."""
    problems = []

    duplicates = data.duplicated(["series_id", "period"]).sum()
    if duplicates > 0:
        problems.append(str(duplicates) + " duplicated periods")

    for series_id in series["series_id"]:
        rows = data[data["series_id"] == series_id]
        if len(rows) < 20:
            problems.append(series_id + " has only " + str(len(rows)) + " values")

    newest = data["date"].max()
    age_in_days = (pd.Timestamp.today() - newest).days
    if age_in_days > 200:
        problems.append("the newest value is from " + str(newest.date()) + " - data looks stale")

    if problems:
        print("\nData checks failed. Nothing was saved. Problems:")
        for problem in problems:
            print("  -", problem)
        sys.exit(1)


# ---------------------------------------------------------------------------
# 5. Revisions: which numbers did GUS change since the last bulletin?
# ---------------------------------------------------------------------------

def log_revisions(new_data, edition):
    old_file = OUTPUT_FOLDER / "indicators.csv"
    if not old_file.exists():
        return 0

    old_data = pd.read_csv(old_file)
    merged = old_data.merge(new_data, on=["series_id", "period"], suffixes=("_old", "_new"))
    changed = merged[(merged["value_old"] - merged["value_new"]).abs() > 0.0001]

    if changed.empty:
        return 0

    log = changed[["series_id", "period", "value_old", "value_new"]].copy()
    log.insert(0, "bulletin", edition)

    log_file = OUTPUT_FOLDER / "revisions_log.csv"
    write_header = not log_file.exists()
    log.to_csv(log_file, mode="a", header=write_header, index=False)
    return len(log)


# ---------------------------------------------------------------------------
# 6. SQL reports and website files
# ---------------------------------------------------------------------------

def run_sql_reports(data, series):
    REPORTS_FOLDER.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.register("indicators", data)
    con.register("series", series.drop(columns=["check_title", "check_unit"]))

    for sql_file in sorted(SQL_FOLDER.glob("*.sql")):
        result = con.sql(sql_file.read_text(encoding="utf-8")).df()
        name = sql_file.stem[3:]  # "01_latest_values" -> "latest_values"
        result.to_csv(REPORTS_FOLDER / (name + ".csv"), index=False)
        print("  report", name + ".csv", "-", len(result), "rows")


def write_site_files(data, series, edition):
    """Small JSON files for the live chart on the portfolio website."""
    SITE_FOLDER.mkdir(parents=True, exist_ok=True)

    on_site = series[series["on_website"] == "yes"]
    output = {"bulletin": edition, "series": []}
    for _, s in on_site.iterrows():
        rows = data[data["series_id"] == s["series_id"]]
        output["series"].append({
            "id": s["series_id"],
            "name": s["name"],
            "unit": s["unit"],
            "dates": rows["date"].dt.strftime("%Y-%m").tolist(),
            "values": rows["value"].round(2).tolist(),
        })

    with open(SITE_FOLDER / "indicators.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False)

    latest = pd.read_csv(REPORTS_FOLDER / "latest_values.csv")
    latest.to_json(SITE_FOLDER / "latest_values.json", orient="records", force_ascii=False, indent=1)


# ---------------------------------------------------------------------------

def main():
    force = "--force" in sys.argv

    print("Looking for the newest bulletin...")
    year, month, url = find_latest_bulletin()
    edition = str(year) + "-" + str(month).zfill(2)
    print("  newest bulletin:", edition)

    metadata_file = OUTPUT_FOLDER / "metadata.json"
    if metadata_file.exists() and not force:
        old_metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
        if old_metadata["bulletin"] == edition:
            print("Data is already up to date. Nothing to do.")
            return

    print("Downloading tables...")
    files = download_tables(url)

    print("Reading Excel files...")
    series = pd.read_csv(FOLDER / "series.csv")
    data = build_indicators(files, series)
    check_data(data, series)

    revisions = log_revisions(data, edition)
    print("  values revised by GUS since the last bulletin:", revisions)

    data.to_csv(OUTPUT_FOLDER / "indicators.csv", index=False, date_format="%Y-%m-%d")
    print("  saved indicators.csv -", len(data), "rows,", data["series_id"].nunique(), "series")

    print("Running SQL reports...")
    run_sql_reports(data, series)
    write_site_files(data, series, edition)

    metadata = {
        "bulletin": edition,
        "bulletin_url": url,
        "updated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "series": int(data["series_id"].nunique()),
        "rows": int(len(data)),
        "first_period": data["date"].min().strftime("%Y-%m"),
        "last_period": data["date"].max().strftime("%Y-%m"),
        "values_revised": revisions,
    }
    metadata_file.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print("Done.")


if __name__ == "__main__":
    main()
