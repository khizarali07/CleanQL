# CleanQL

CleanQL is a small language for repeatable CSV cleaning. Flex and Bison parse each script; a Python runner writes clean rows and quarantines rows rejected by missing-value or type checks.

## Open and run the project

1. Install **Visual Studio Code**, **Python 3**, **WinFlexBison**, and **MinGW GCC**.
2. In VS Code, choose **File → Open Folder** and select the folder that contains this README, `build.bat`, and `dataclean.py`.
3. Open a terminal in VS Code with **Terminal → New Terminal**. In PowerShell, add Flex/Bison and GCC to PATH, then build the parser:

   ```powershell
   $env:Path = "$env:LOCALAPPDATA\Programs\WinFlexBison;C:\msys64\ucrt64\bin;$env:Path"
   .\build.bat
   ```

   If MinGW GCC is installed elsewhere, replace `C:\msys64\ucrt64\bin` with its `bin` folder. Build again after changing the grammar or scanner.

4. Run the included small example:

   ```powershell
   python dataclean.py examples\sales.dc
   ```

   The clean CSV and rejected-row CSV are written to `examples\datasets\output`.

## Write a CleanQL script

The `examples` folder contains `.dc` scripts and a `datasets` folder. Keep CSV inputs and generated outputs in `examples\datasets`; paths in a script are relative to the script’s folder. This example validates a retail CSV and writes rejected rows separately:

```text
LOAD "datasets/online_retail.csv";
REMOVE NULLS IN CustomerID;
VALIDATE Quantity AS INTEGER;
VALIDATE UnitPrice AS DECIMAL;
FILTER WHERE Quantity > 0;
RENAME CustomerID TO customer_id;
EXPORT TO "datasets/output/online_retail_clean.csv" REJECTS TO "datasets/output/online_retail_rejected.csv";
```

Rules:

- Start with one `LOAD` and finish with one `EXPORT TO`.
- End every statement with a semicolon. Commands run in order.
- Put file paths in double quotes. Column names can be plain names or quoted names such as `"Net Amount"`.
- `REMOVE NULLS IN column` keeps rows with values and quarantines rows where the field is blank, `NULL`, `NA`, or `NaN`, ignoring case and surrounding spaces.
- `FILTER WHERE column operator number` accepts `>`, `<`, `>=`, `<=`, `==`, or `!=`. Rows with blank, non-numeric, or infinite values do not pass.
- `RENAME old_name TO new_name` changes a column header.
- `VALIDATE column AS INTEGER` or `VALIDATE column AS DECIMAL` quarantines non-missing values that do not match the requested type. Missing markers remain for `REMOVE NULLS`. Integers use signed digits; decimals accept finite numbers with an optional exponent.
- If a script uses `REMOVE NULLS` or `VALIDATE`, its final `EXPORT TO` must include `REJECTS TO`. The reject CSV records the source row, failed column, value, expected type or non-null rule, reason, and original fields. Rejected rows stay available for review. `FILTER` removes rows outside the requested selection without adding them to the reject file.
- Validation checks text values but does not convert them.

To run your script from the project folder:

```powershell
python dataclean.py examples\my_pipeline.dc
```

The output path is relative to the script. The runner creates its output folder if needed. Keep the input and output paths different. Generated CSVs stay under `examples\datasets\output`.

## Larger datasets

Large CSV datasets are in `examples\datasets`:

- `examples\datasets\online_retail.csv` — 541,909 transactions. Source: [Kaggle Online Retail](https://www.kaggle.com/datasets/carrie1/ecommerce-data); original data from the [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/352/online+retail), licensed CC BY 4.0.
- `examples\datasets\online_retail_ii.csv` — 1,067,371 transactions. Source: [Kaggle Online Retail II](https://www.kaggle.com/datasets/mashlyn/online-retail-ii-uci).
- `examples\datasets\retail_warehouse\` — 12 related CSV tables with over one million rows in total. Source: [Kaggle Retail Data Warehouse](https://www.kaggle.com/datasets/datarspectrum/retail-data-warehouse-12-table-1m-rows-dataset). The Kaggle page marks its license as “Other”; check the dataset description before redistributing those files.
- `examples\datasets\nyc_yellow_taxi_10m.csv` — 10,000,000 trips from January through March 2023 and the first 615,513 records from April. It was converted from the [NYC Taxi and Limousine Commission's monthly trip files](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) for a large-file run.

Run the included pipelines from the project folder:

```powershell
python dataclean.py examples\online_retail.dc
python dataclean.py examples\online_retail_ii.dc
python dataclean.py examples\warehouse_order_items.dc
python dataclean.py examples\nyc_taxi_10m.dc
```

Clean and rejected CSVs go to `examples\datasets\output`. In Online Retail, 135,080 rows have no CustomerID; CleanQL retains them in the reject file instead of losing them. After the remaining steps, the clean output has 397,924 rows. Online Retail II has 243,007 rows with no customer ID and writes them to its reject file. The warehouse example found no invalid quantity or price values and keeps 450,046 of 600,000 rows with `qty >= 2`.

The 10-million-row taxi run quarantined 236,179 trips with missing passenger counts. It found no invalid decimal values in `fare_amount` or `total_amount`, and filtered out 88,470 trips with non-positive fares. The clean file has 9,675,351 rows. On the development computer, the run took about 52 seconds and the Python process used about 19 MB of resident memory. Runtime varies by computer and storage.

## Run the checks

After building the parser, run:

```powershell
python -m unittest discover -s tests -v
```

The checks cover filtering, missing and invalid values, integer and decimal validation, renaming, CSV quoting, Latin-1 input, syntax and column errors, malformed rows, non-finite thresholds, path collisions, and preservation of existing outputs after a late error.


## Team

- Roman Afzal — 26L-7832
- Hafiz Muhammad Khizar Ali — 26L-7812
- Abdul Hannan Faisal — 26L-7815

## Project files

| File or folder | What it contains |
|---|---|
| `build.bat` | Generates and compiles the Flex scanner and Bison parser. |
| `dataclean.py` | Validates the parsed plan, reads CSV data, applies cleaning steps, and writes CSV output. |
| `grammar.bnf` | Human-readable grammar for CleanQL scripts. |
| `src/dataclean.l` | Flex rules for recognizing CleanQL words, strings, numbers, and operators. |
| `src/dataclean.y` | Bison grammar; writes a JSON plan for the Python runner. |
| `src/main.c` | Starts the parser and writes its plan file. |
| `examples/sales.dc` | Small example script. |
| `examples/bad_column.dc` | Deliberately invalid script for a missing-column error. |
| `examples/bad_syntax.dc` | Deliberately invalid script for a syntax error. |
| `examples/datasets/` | CSV inputs, datasets, and generated output files. |
| `examples/datasets/raw_sales.csv` | Small sample input for the sales example. |
| `examples/datasets/online_retail.csv` | 541,909-row Online Retail test input. |
| `examples/online_retail.dc` | Pipeline for Online Retail. |
| `examples/datasets/online_retail_ii.csv` | 1,067,371-row Online Retail II input. |
| `examples/online_retail_ii.dc` | Pipeline for Online Retail II. |
| `examples/datasets/retail_warehouse/` | The 12 CSV tables in the retail warehouse dataset. |
| `examples/warehouse_order_items.dc` | Pipeline for the warehouse order-items table. |
| `examples/nyc_taxi_10m.dc` | Large-file pipeline for the 10-million-row taxi CSV. |
| `examples/datasets/nyc_yellow_taxi_10m.csv` | 10-million-record NYC yellow taxi test input. |
| `examples/datasets/output/` | Generated clean CSVs and rejected rows with reasons. |
| `tests/test_cli.py` | End-to-end checks for the command-line program. |
| `build/` | Created by `build.bat`; contains the compiled parser. |
