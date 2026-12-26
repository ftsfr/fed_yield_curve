# Replication notes: the Federal Reserve yield curve

The method in detail, comparisons with the papers, and limits of the data. For how to get the data, see the [README](../README.md).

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

On that sample the RMS gap between actual and predicted yields is 3.6 basis points on 2005-05-24 and 3.8 on 2006-05-09.

Our observations on the paper and the published file:

- Page 20 calls the par curve in Figure 2 continuously compounded. The line matches the
  coupon-equivalent `SVENPY` series (peak near 5.37%; the continuous version peaks near 5.30%).
- The axes of Figure 3 are labelled basis points, but the values look like percentage points: the
  5 to 10 year panel lies between about 0.01 and 0.05 in 2005 and 2006, and we find 5.0 basis points
  on 2005-05-24 and 1.3 on 2006-05-09.
- On 2011-08-03 the published par yields differ from those implied by the same day's parameters by
  up to 6 basis points. The zero-coupon yields agree with the parameters on every date.

## Papers

### Primary Paper

- **Gurkaynak, Sack, and Wright (2007)** - "The U.S. Treasury yield curve: 1961 to the present"
  - Journal of Monetary Economics 54.8 (2007): 2291-2304
  - The method behind the yield curve published by Federal Reserve staff

### Key Findings

- The Svensson (1994) parametric model provides a good fit to Treasury yields
- Zero-coupon yields can be reliably estimated from coupon bond prices
- Federal Reserve staff still use the method for the curve they publish
