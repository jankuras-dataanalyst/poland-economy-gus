# STEP 2: take 49 indicators out of the GUS Excel files with pandas and save the tables used by Power BI.

import warnings

import pandas as pd

warnings.filterwarnings("ignore", message="Cannot parse header or footer")  # Excel print settings, not needed here

# the indicators shown on my website and in the notebook
MAIN = ["cpi_yoy", "nbp_reference_rate", "unemployment_rate", "wage", "real_wage_yoy", "gdp_yoy", "retail_sales_yoy",
        "industrial_production_yoy", "consumer_confidence", "dwellings_completed", "hard_coal"]

# 1. My list of indicators: the sheet and the column of each one, its name, category and unit
series = pd.read_csv("data/raw/series.csv")

# 2. Read the Excel sheets: number 0 is the first sheet (monthly data), number 2 is the third one (quarterly data).
#    "header" is the row where GUS numbers the columns, so after reading they are called 1, 2, 3, ...
sheets = {
    "table 1 monthly": pd.read_excel("data/raw/table_01.xlsx", sheet_name=0, header=2, index_col=0),
    "table 1 quarterly": pd.read_excel("data/raw/table_01.xlsx", sheet_name=2, header=2, index_col=0),
    "table 54 monthly": pd.read_excel("data/raw/table_54.xlsx", sheet_name=0, header=2, index_col=0),
    "table 61 monthly": pd.read_excel("data/raw/table_61.xlsx", sheet_name=0, header=3, index_col=0),
}

# 3. Check the titles: if GUS has moved a column, the script stops here and saves nothing.
#    In merged cells only the first one has the text, so I copy it to the right (ffill).
for row in series.itertuples():
    titles = sheets[row.sheet].head(4).ffill(axis=1)
    title = titles[row.column].astype(str).str.cat(sep=" ")
    assert row.expected_title in title, f"Column {row.column} should be '{row.name}', but its title is: {title}"

# 4. From wide to long: one row = one indicator in one month (Power Query calls it "unpivot")
tables = []
for name, sheet in sheets.items():
    table = sheet.melt(ignore_index=False, var_name="column", value_name="value")
    table["sheet"] = name
    tables.append(table)
data = pd.concat(tables).reset_index(names="period")
data = data.merge(series, on=["sheet", "column"])  # only the columns from my list are left

# 5. Dates: "2026 M11" -> 2026-11-01. A quarter gets the date of its first month: "2026 Q3" -> 2026-07-01
data["period"] = data["period"].replace({"Q1": "M01", "Q2": "M04", "Q3": "M07", "Q4": "M10"}, regex=True)
data["date"] = pd.to_datetime(data["period"], format="%Y M%m", errors="coerce")

# 6. Numbers: a dot in Excel means "no data yet". Rows without a date are the titles.
data["value"] = pd.to_numeric(data["value"], errors="coerce")
data = data.dropna(subset=["date", "value"])

# 7. GUS writes a rise of 3.1% as 103.1 (a year earlier = 100), so I subtract 100
is_change = data["unit"].str.startswith("% change")
data.loc[is_change, "value"] = data["value"] - 100
data["value"] = data["value"].round(2)

# 8. One column per indicator, one row per month: easier for calculations and charts
wide = data.pivot(index="date", columns="series_id", values="value")

# 9. What can the average wage buy? I multiply the monthly changes of prices to get the price level
price_level = (1 + wide["cpi_mom"] / 100).cumprod()
price_level = price_level / price_level.iloc[0] * 100  # January 2010 = 100
wages = wide[["wage", "real_wage_yoy"]].copy()
wages["price_level"] = price_level.round(2)
wages["wage_in_2010_prices"] = (wages["wage"] / price_level * 100).round()
wages = wages.dropna()

# 10. Which shops are growing? The average growth of the last 12 months
retail = data[(data["sheet"] == "table 54 monthly") & (data["name"] != "Retail sales: total")]
retail = retail[retail["date"] > retail["date"].max() - pd.DateOffset(months=12)]
retail = retail.groupby("name", as_index=False)["value"].mean()
retail = retail.sort_values("value", ascending=False).round(1)
retail["name"] = retail["name"].str.replace("Retail sales: ", "")
retail = retail.rename(columns={"name": "shop_type", "value": "growth_12m"})

# 11. GUS corrects older numbers: compare with the previous version and add the differences to my list
previous = pd.read_csv("data/clean/indicators.csv", parse_dates=["date"])
both = previous.merge(data, on=["series_id", "date"], suffixes=("_old", "_new"))
changed = both[both["value_old"] != both["value_new"]]
changed = changed[["series_id", "date", "value_old", "value_new"]]
changed["bulletin"] = pd.read_csv("data/raw/bulletin.csv")["bulletin"][0]
revisions = pd.read_csv("data/clean/revisions.csv", parse_dates=["date"])
revisions = pd.concat([revisions, changed])

# 12. Checks: if something is wrong, the script stops here and saves nothing
my_real_growth = wages["wage_in_2010_prices"].pct_change(12) * 100
assert data["series_id"].nunique() == len(series), "Some indicators have no data"
assert data["date"].max() > pd.Timestamp.today() - pd.Timedelta(days=100), "The data is older than three months"
assert (my_real_growth - wages["real_wage_yoy"]).abs().max() < 2, "My real wage growth does not agree with GUS"
assert (changed["series_id"].value_counts() < 100).all(), "Too many numbers of one indicator have changed"

# 13. Save the tables
data[["series_id", "date", "value"]].to_csv("data/clean/indicators.csv", index=False)
series[["series_id", "name", "category", "unit"]].to_csv("data/clean/series.csv", index=False)
wide[MAIN].to_csv("data/clean/main_indicators.csv")
wages.to_csv("data/clean/wages.csv")
retail.to_csv("data/clean/retail.csv", index=False)
revisions.to_csv("data/clean/revisions.csv", index=False)

print("Saved", len(data), "values. Numbers corrected by GUS:", len(changed))
