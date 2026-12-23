# Federal Reserve Yield Curve Pipeline

This pipeline downloads the Treasury yield curve that Federal Reserve staff publish and
puts it in the FTSFR format.

## Data Source

The data is publicly available from the [Federal Reserve](https://www.federalreserve.gov/data/nominal-yield-curve.htm).

## Reference

Gurkaynak, Refet S., Brian Sack, and Jonathan H. Wright. "The US Treasury yield curve: 1961 to the present."
Journal of Monetary Economics 54.8 (2007): 2291-2304.

## Outputs

- `ftsfr_treas_yield_curve_zero_coupon.parquet`: Daily zero-coupon Treasury yields (1Y to 30Y),
  in percent, continuously compounded

## Usage

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/). On the first run it installs Python and every
   package, at the versions in `uv.lock`

2. Run the pipeline:
   ```bash
   uv run doit
   ```

3. View the generated documentation in `docs/index.html`

No credentials are required for the core pipeline.

## Optional: WRDS / CRSP Treasury Data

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

## Yield Data

The dataset contains zero-coupon yields (SVENY01 to SVENY30) for maturities from 1 to 30 years,
in percent and continuously compounded. Longer maturities start later:

| Maturities | First date |
|------------|------------|
| 1 to 7 years | 1961-06-14 |
| 8 to 10 years | 1971-08-16 |
| 11 to 15 years | 1971-11-15 |
| 16 to 20 years | 1981-07-02 |
| 21 to 30 years | 1985-11-25 |

Averages by maturity over the whole file therefore cover different periods.

## How This Relates to the Paper

The pipeline estimates nothing. Federal Reserve staff fit the curve with the paper's method
and publish the results, daily data that are
[generally posted once a week](https://www.federalreserve.gov/data/nominal-yield-curve.htm).
The Fed calls the model a staff research product, not an official statistical release. Page
numbers below are those of the working paper,
[FEDS 2006-28](https://www.federalreserve.gov/pubs/feds/2006/200628/200628pap.pdf).

What the file holds:

- **Compounding** (paper's Table 1). Zero-coupon yields (`SVENY`) and instantaneous forwards
  (`SVENF`) are continuously compounded. Par yields (`SVENPY`) and the one-year forwards
  (`SVEN1F`), which are par forwards, are coupon-equivalent (semiannual).
- **Before 1980** the curve is Nelson-Siegel: `BETA3` is 0 and `TAU2` holds -999.99, a code and
  not a value (the paper says both are set to zero). It is left as published in
  `fed_yield_curve_all.parquet`. The FTSFR file has yields only and no codes.

What the CRSP notebook does: it prices individual notes and bonds off the published curve and
compares them with CRSP prices. `gsw_estimation_sample` in `src/gsw_pricing.py` applies the
paper's sample (pp. 17-18). Differences that remain: CRSP's dated date stands in for the issue
date; the paper's ad hoc exclusions are not fully known (it
names one, the 3 5/8% note of May 2013, without dates); from December 1987 the paper used New York Fed
quotes that are not public; and flower bonds are not removed from Figure 1, because CRSP's flag for
them is not in our pull.

Until December 2026 Figures 2 and 6 used every quoted note and bond, and coupon dates drifted by
up to three days for month-end maturities. The RMS gap between actual and predicted yields was
5.8 basis points on 2005-05-24 and 12.0 on 2006-05-09; on the paper's sample it is 3.6 and 3.8,
nearly all of it from the sample. The published yields were never affected.

Our observations on the paper and the published file:

- Page 20 calls the par curve in Figure 2 continuously compounded. The line matches the
  coupon-equivalent `SVENPY` series (peak near 5.37%; the continuous version peaks near 5.30%).
- The axes of Figure 3 are labelled basis points, but the values look like percentage points: the
  5 to 10 year panel lies between about 0.01 and 0.05 in 2005 and 2006, and we find 5.0 basis points
  on 2005-05-24 and 1.3 on 2006-05-09.
- On 2011-08-03 the published par yields differ from those implied by the same day's parameters by
  up to 6 basis points. The zero-coupon yields agree with the parameters on every date.

## Academic References

### Primary Paper

- **Gurkaynak, Sack, and Wright (2007)** - "The U.S. Treasury yield curve: 1961 to the present"
  - Journal of Monetary Economics 54.8 (2007): 2291-2304
  - The method behind the yield curve published by Federal Reserve staff

### Key Findings

- The Svensson (1994) parametric model provides a good fit to Treasury yields
- Zero-coupon yields can be reliably estimated from coupon bond prices
- Federal Reserve staff still use the method for the curve they publish
