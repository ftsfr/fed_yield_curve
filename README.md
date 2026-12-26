# Federal Reserve Yield Curve

Daily zero-coupon US Treasury yields for maturities of 1 to 30 years, from June 1961 to the present, as published by Federal Reserve staff.

**Replication.** The yields are the Federal Reserve's own, and the pipeline replicates Figures 4 and 5 of Gürkaynak, Sack, and Wright (2007), as well as Figures 1, 2 and 6 if you have WRDS (see the [replication notes](docs_src/replication_notes.md#how-this-relates-to-the-paper)).

## What you get

| File in `_data/` | Content |
|---|---|
| `ftsfr_treas_yield_curve_zero_coupon.parquet` | 30 daily series, `SVENY01` to `SVENY30` (maturity in years) |

Columns: `unique_id` (the maturity), `ds` (date) and `y` (yield in percent, continuously compounded).

## Quickstart

You need [uv](https://docs.astral.sh/uv/getting-started/installation/). No account is required.

```bash
git clone https://github.com/ftsfr/fed_yield_curve.git
cd fed_yield_curve
uv run doit
```

The files are written to `_data/`, and a site with charts and documentation to `docs/index.html`.

### Check that your data match ours

To match the data used on the current version of the FTSFR website, run:

```bash
uv run chartbook lock --check
```

It compares your files with the hashes in `chartbook.lock`. They match if every line has a ✓: `exact match`, or
`rows match through <date>` if your pull has newer rows. A ✗ names the dates that differ, for example because the source
has revised its data.

## Before you use the data

Longer maturities start later, so averages over the whole file cover different periods:

| Maturities | First date |
|------------|------------|
| 1 to 7 years | 1961-06-14 |
| 8 to 10 years | 1971-08-16 |
| 11 to 15 years | 1971-11-15 |
| 16 to 20 years | 1981-07-02 |
| 21 to 30 years | 1985-11-25 |

## Method

The pipeline estimates nothing. The Federal Reserve fits the curve with the method of Gürkaynak, Sack, and Wright (2007), and we put it in the FTSFR format.

### Optional: WRDS / CRSP Treasury data

If you have a [WRDS](https://wrds-www.wharton.upenn.edu/) account, you can
additionally enable the CRSP Treasury pull, which powers the reproduction of
Figures 1, 2, and 6 from Gurkaynak, Sack, and Wright (2007) in the
`gsw_crsp_replication_ipynb` notebook:

1. Copy `.env.example` to `.env` and set `WRDS_USERNAME` to your WRDS username
   (store your password in `~/.pgpass`, or let the `wrds` package prompt for it).
2. Rerun `uv run doit`.

Without a WRDS username, `uv run doit` still completes: the `pull:crsp_treasury` task
prints a note instead of pulling, and the replication notebook is built with the
CRSP-based figures skipped. Figures 4 and 5 of the paper need only the public
Fed data and are always reproduced in the summary notebook.

## Data sources

- **[Federal Reserve](https://www.federalreserve.gov/data/nominal-yield-curve.htm):** nominal yield curve, a staff research product and not an official statistical release

## References

- Gürkaynak, R., B. Sack, and J. Wright (2007). "The U.S. Treasury Yield Curve: 1961 to the Present." *Journal of Monetary Economics* 54(8), 2291-2304.

## More

- [Replication notes](docs_src/replication_notes.md): the method in detail, comparisons with the papers, and limits of the data
- [Changelog](CHANGELOG.md): changes to the data
