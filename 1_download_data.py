# STEP 1: download the newest Statistical Bulletin from the website of Statistics Poland (GUS).
# It is published once a month as a page with 63 Excel tables. I need three of them: 1, 54 and 61.

import re
from datetime import date
from urllib.parse import urljoin

import pandas as pd
import requests

BULLETINS = "https://stat.gov.pl/obszary-tematyczne/inne-opracowania/informacje-o-sytuacji-spoleczno-gospodarczej/"


def download(address):
    """Download a page or a file. An error stops the script."""
    response = requests.get(address, timeout=60)
    response.raise_for_status()
    return response


def find_link(page, text):
    """Return the address of the first link on the page that contains the given text."""
    for link in re.findall(r'href="(.*?)"', page.text):
        # Links with "?" only change the look of the page (its contrast) and can lead to an old bulletin
        if text in link and "?" not in link:
            return urljoin(page.url, link)  # adds "https://stat.gov.pl" if the link does not have it
    raise ValueError(f"There is no link with '{text}' on the page {page.url}")


# Find the newest bulletin. Its address ends with, for example, nr-112026,4,180.html (number 11 of 2026)
address = find_link(download(BULLETINS), "biuletyn-statystyczny-nr-")
number = address.split("-nr-")[1].split(",")[0]        # "112026"
bulletin = number[-4:] + "-" + number[:-4].zfill(2)    # "2026-11"

# Download the three tables, but only if I do not have this bulletin yet
saved = pd.read_csv("data/raw/bulletin.csv")
if bulletin <= saved["bulletin"][0]:
    print("There is no new bulletin, I already have", saved["bulletin"][0])
else:
    page = download(address)
    for table in ["01", "54", "61"]:
        excel = download(find_link(page, f"/tabl{table}_"))
        with open(f"data/raw/table_{table}.xlsx", "wb") as file:
            file.write(excel.content)

    # Save where the files come from and when I downloaded them
    source = pd.DataFrame({"bulletin": [bulletin], "page": [address], "downloaded": [date.today()]})
    source.to_csv("data/raw/bulletin.csv", index=False)
    print("Downloaded the bulletin", bulletin)
