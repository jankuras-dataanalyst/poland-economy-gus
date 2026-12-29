# Polish economy in numbers (GUS)

Every month Statistics Poland (GUS) publishes the Statistical Bulletin: dozens of Excel tables made for reading, not for analysis.
This project takes 49 indicators out of three of these files (prices, wages, jobs, industry, shops, foreign trade, GDP and the mood of consumers),
turns them into one clean table with pandas and shows them in a Power BI report.
The data starts in 2010 and is updated automatically after every new bulletin.

**[Open the Power BI report](https://app.powerbi.com/view?r=eyJrIjoiZjZjYmJjMDAtOWFlZC00MTA3LTk2NTQtY2JjZDkwYTdkNDk2IiwidCI6IjA1YzZhY2MwLWY5MzktNDg0OC1hMzA5LTgyZjkyOWQ0MzQyMSJ9)** ·
**[Project page with live numbers](https://jankuras-dataanalyst.github.io/portfolio/projects/poland-economy-gus.html)**

**Tools:** Excel files as the source, Python (pandas, matplotlib, seaborn), Power BI, GitHub Actions

## What the data shows

Data from the November 2026 bulletin. All charts and calculations are in [3_analysis.ipynb](3_analysis.ipynb).

- **Inflation peaked at 18.4%** in February 2023. The central bank raised its interest rate from 0.1% to 6.75% within a year.
- **The average wage is 2.6 times as high as in 2010, but it can buy only 52% more** (2025 compared with 2010).
- **Real wages were falling for 10 months in a row,** from August 2022 to May 2023.
- **Unemployment fell from 14.4%** in February 2013 **to 4.9%** in June 2024, the lowest value since 2010.
- **The newest numbers can still change:** GUS corrected 35 of them between the October and the November bulletin.

![Inflation and the NBP interest rate](images/inflation.png)

![Average wage and the same wage in 2010 prices](images/wages.png)

## How it works

| Step | File | What it does |
|---|---|---|
| 1 | [1_download_data.py](1_download_data.py) | finds the newest bulletin on the GUS website and downloads three Excel files to `data/raw` |
| 2 | [2_prepare_data.py](2_prepare_data.py) | takes the 49 indicators out of the Excel files, checks them, calculates the wage in 2010 prices, saves the tables in `data/clean` |
| 3 | [3_analysis.ipynb](3_analysis.ipynb) | answers seven questions with simple tables and charts |
| 4 | [Polish Economy Dashboard.pbix](Polish%20Economy%20Dashboard.pbix) | the Power BI report, it reads the tables from `data/clean` on GitHub |

GitHub Actions runs steps 1 and 2 every Monday and saves the new files here ([update-data.yml](.github/workflows/update-data.yml)).
If there is no new bulletin, nothing changes.

**The main idea is to turn a wide sheet into a long table.** In the GUS file every indicator is a separate column with a number.
In my table every row is one indicator in one month, so filters and charts always work on the same column:

```
 GUS Excel file (wide)                data/clean/indicators.csv (long)

 period      column 65   column 7     series_id   date         value
 2026 M10    103.5       9405.19      cpi_yoy     2026-10-01   3.5
 2026 M11    103.1       9597.30      cpi_yoy     2026-11-01   3.1
                                      wage        2026-10-01   9405.19
                                      wage        2026-11-01   9597.3
```

The list of the indicators is in [data/raw/series.csv](data/raw/series.csv): the sheet, the number of the column, a piece of its Polish title,
an English name and the unit.

## Tables in data/clean

| File | One row is | Columns |
|---|---|---|
| `indicators.csv` | one indicator in one month (or quarter) | series_id, date, value |
| `series.csv` | one indicator | series_id, name, category, unit |
| `main_indicators.csv` | one month | the 11 most important indicators side by side |
| `wages.csv` | one month | average wage, its real growth, level of prices, the wage in January 2010 prices |
| `retail.csv` | one type of shop | average growth of sales in the last 12 months |
| `revisions.csv` | one corrected number | old value, new value, the bulletin with the correction |

## What I had to watch out for

- **Headers made for people:** merged cells, two languages in one cell, dots instead of missing values. pandas copies the merged titles to the right and turns the dots into empty values.
- **A column can move:** the script first checks that all 49 columns still have the expected title. If one does not, it stops and saves nothing.
- **103.1 means +3.1%:** GUS publishes changes as "a year earlier = 100". I subtract 100 once, in step 2, so all the other files show simple percentages.
- **Not every table is stable:** I compared bulletins from January 2025 to November 2026 and chose tables whose columns did not change. Tables 33 and 40 were rejected, because GUS changed them in 2026.
- **Is my calculation right?** The growth of the wage in 2010 prices differs from the real growth published by GUS by 0.2 percentage points on average and by 0.8 at most.

## Run it on your computer

```
pip install -r requirements.txt
python 1_download_data.py
python 2_prepare_data.py
```

Then open `3_analysis.ipynb` in VS Code or Jupyter.

## Author and licence

Jan Kuraś, Data Analyst. The code is available under the [MIT licence](LICENSE).

The data comes from the [Statistical Bulletin](https://stat.gov.pl/obszary-tematyczne/inne-opracowania/informacje-o-sytuacji-spoleczno-gospodarczej/) of Statistics Poland (GUS).
The number of the bulletin, its address and the day of the download are in [data/raw/bulletin.csv](data/raw/bulletin.csv).
The tables in `data/clean` were processed by me, and GUS is not responsible for the result.
If you use the data, follow the [GUS rules](https://bip.stat.gov.pl/kontakt/ponowne-wykorzystywanie-informacji-sektora-publicznego/) (in Polish): name the source and the dates and say that the data was processed.
This is a portfolio project, not financial advice, and it is not connected with GUS.
