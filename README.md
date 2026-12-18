# Checking music royalty claims: a DDEX example

A one-day exploration of public sample files from [DDEX](https://kb.ddex.net/implementing-each-standard/digital-sales-reporting-message-suite-(dsr)/dsr-samples/), the organisation that sets data standards for the music industry.

The files show a streaming service reporting its usage, two licensors claiming royalties on it, and the disputes and correction that follow. I checked whether the claims match the usage, whether the shares and amounts are right, and whether the correction fixed everything.

![Three charts: streams, shares and amounts](summary.png)

**Conclusion:** the service disputed some claims, and Licensor 1 corrected them, but some errors remained. Two songs have swapped streams, so California Girls is claimed at €32.91 instead of about €3.31.

## Files

| File | Content |
|---|---|
| [`ddex_claims_exploration.ipynb`](ddex_claims_exploration.ipynb) | The exploration, step by step, in Python (pandas, matplotlib) |
| `ddex_claims_exploration.html` | The same notebook as a web page. Download it and open it in a browser. |
| [`checks.sql`](checks.sql) | The same checks in SQL |
| `load.py` | Loads the files into SQLite and runs `checks.sql` |

## Run it yourself

1. Download the DSR-2655 CDM samples from the DDEX page above, and put the files in a folder named `data`.
2. Install the packages: `pip install pandas openpyxl matplotlib`
3. Open the notebook and run all cells. For the SQL version, run `python load.py data`.

The DDEX files are not included in this repository. All names, shares and amounts in them are sample data.
