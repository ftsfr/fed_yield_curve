# ---
# jupyter:
#   jupytext:
#     cell_metadata_filter: -all
#     formats: ipynb,py:percent
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.18.1
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # GSW (2007) Figure Replication with CRSP Treasury Data
#
# This notebook reproduces Figures 1, 2, and 6 from Gurkaynak, Sack, and Wright
# (2007) using per-security CRSP Treasury data from WRDS.
#
# **The CRSP data is an optional dependency of this pipeline.** The core pipeline
# needs no credentials, and this notebook always builds — but the figure
# reproductions below are skipped unless the CRSP data has been pulled. To enable
# them, copy `.env.example` to `.env`, set `WRDS_USERNAME` to your WRDS account,
# and rerun `doit` (see the "Optional: WRDS / CRSP Treasury data" section of the
# README).
#
# Figures 4 and 5 of the paper need only the published Fed data and are reproduced
# in the companion notebook `summary_fed_yield_curve_ipynb`.
#
# **What is compared.** Nothing is estimated here. The curve is the one the Fed
# publishes; Figures 2 and 6 price individual securities off it and compare the
# result with their CRSP prices. Two limits apply to both figures:
#
# - *Sample.* The paper plots the securities it uses to fit the curve (pp. 17-18 of
#   the working paper, FEDS 2006-28). `gsw_estimation_sample` in `src/gsw_pricing.py`
#   applies those rules: notes and bonds only, no callable issues, at least three
#   months to maturity, no 20-year bonds from 1996, and not the two latest issues of
#   each original term. CRSP's dated date stands in for the issue date. The paper's
#   ad hoc exclusions are not fully known (it names one, the 3 5/8% note of May 2013,
#   without dates), so they are not applied.
# - *Prices.* From December 1987 the paper uses quotes from the Federal Reserve Bank
#   of New York, which are not public. We use CRSP quotes, so single points differ.
#
# Reference:
#
# - Gurkaynak, Refet S., Brian Sack, and Jonathan H. Wright. "The US Treasury yield
#   curve: 1961 to the present." *Journal of Monetary Economics* 54.8 (2007): 2291-2304.

# %%
import warnings

import chartbook
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.collections import LineCollection

import gsw_pricing as gp

BASE_DIR = chartbook.env.get_project_root()
DATA_DIR = BASE_DIR / "_data"

warnings.filterwarnings("ignore")

# %%
# CRSP Treasury data is optional. When it is absent, this notebook still builds:
# each figure cell below prints instructions instead of failing.
CRSP_INFO_PATH = DATA_DIR / "CRSP_TFZ_INFO.parquet"
CRSP_DAILY_PATH = DATA_DIR / "CRSP_TFZ_DAILY.parquet"
HAS_CRSP = CRSP_INFO_PATH.exists() and CRSP_DAILY_PATH.exists()

MISSING_NOTE = (
    "CRSP Treasury data not found -- figure skipped.\n"
    "To enable this reproduction, set WRDS_USERNAME in .env (copy .env.example)\n"
    "and rerun `doit`. See the README section 'Optional: WRDS / CRSP Treasury data'."
)

df_all = pd.read_parquet(DATA_DIR / "fed_yield_curve_all.parquet")
if HAS_CRSP:
    df_info = pd.read_parquet(CRSP_INFO_PATH)
    df_daily = pd.read_parquet(CRSP_DAILY_PATH)
    print("CRSP Treasury data found -- reproducing GSW Figures 1, 2, and 6.")
else:
    print(MISSING_NOTE)

# %% [markdown]
# ## Figure 1

# %% [markdown]
# For reference, figure_1.png:
#
# ![Figure 1](../assets/figure_1.png)

# %% [markdown]
# We reproduce this figure from the CRSP Treasury issue table
# (`CRSP_TFZ_INFO.parquet`, pulled via `doit pull:crsp_treasury`). Each noncallable
# note/bond (`itype` 1 or 2) is drawn as a line from its dated date `tdatdt` (at its
# original maturity in years) down to its maturity date `tmatdt` (at 0). The diagonal
# streaks trace each security aging toward maturity. The x-axis starts at 1961 to
# match the paper; our data extends to the present.
#
# The stepped line is the longest maturity the paper reports (p. 19): 7 years from
# June 14, 1961, 10 from August 16, 1971, 15 from November 15, 1971, 20 from July 2,
# 1981, and 30 from November 25, 1985. The published yields start on the same dates.
#
# One difference: the paper leaves out flower bonds (low-coupon bonds accepted at par
# in payment of estate taxes). CRSP flags them, but the flag is not in our pull, so
# they are not removed here. Several long bonds above the stepped line do not appear in
# the paper's figure: eight dated before June 1961, three dated 1964-65, and the 6 3/4%
# bond of February 1993. We have not checked which of them are flower bonds.

# %%
# Reproduce GSW Figure 1: outstanding Treasury securities (years to maturity over time)
if HAS_CRSP:
    info = df_info.dropna(subset=["tdatdt", "tmatdt"])
    issue = mdates.date2num(info["tdatdt"])
    mat = mdates.date2num(info["tmatdt"])
    ytm_at_issue = (info["tmatdt"] - info["tdatdt"]).dt.days / 365.25
    segments = [[(i, y), (m, 0)] for i, y, m in zip(issue, ytm_at_issue, mat)]

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.add_collection(LineCollection(segments, colors="blue", linewidths=0.5))
    last_date = info["tdatdt"].max()
    step_dates = [*pd.to_datetime(list(gp.MAX_MATURITY_FROM)), last_date]
    step_years = [*gp.MAX_MATURITY_FROM.values(), max(gp.MAX_MATURITY_FROM.values())]
    ax.step(step_dates, step_years, where="post", color="black", linewidth=2,
            label="Longest maturity reported by GSW")
    ax.legend(loc="lower right", framealpha=1)
    ax.xaxis_date()
    ax.set_xlim(
        mdates.date2num(pd.Timestamp("1961-01-01")),
        mdates.date2num(last_date),
    )
    ax.set_ylim(0, 35)
    ax.set_title("Outstanding Treasury Securities", fontsize=14)
    ax.set_ylabel("Years to Maturity")
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()
else:
    print(MISSING_NOTE)

# %% [markdown]
# ## Figure 2

# %% [markdown]
# For reference, figure_2.png:
#
# ![Figure 2](../assets/figure_2.png)

# %% [markdown]
# We reproduce all three series from the paper on May 9, 2006:
#
# - **Par Yield** (line) — the fitted par curve from the published `SVENPY01`-`SVENPY30`,
#   which is coupon-equivalent (semiannual), like the yields of the securities.
# - **Predicted Yield** (×) — for each security in the paper's estimation sample, the
#   bond-equivalent yield implied by pricing its cash flows off the Svensson curve
#   (`BETA`/`TAU` params).
# - **Actual Yield** (○) — the bond-equivalent yield of each security's market price
#   (mid of CRSP bid/ask plus accrued interest).
#
# The pricing uses `src/gsw_pricing.py`, with per-security data from
# `CRSP_TFZ_INFO.parquet` (coupon/maturity) and `CRSP_TFZ_DAILY.parquet` (quotes).
# The sample is the paper's, with CRSP's dated date as the issue date, and the prices
# are CRSP's, not the New York Fed quotes the paper used (see the top of this notebook).
#
# The lowest point, a 4% note maturing in September 2007, is 26 basis points below the
# curve in CRSP while its neighbours are within 4. The paper shows no such point.

# %%
# Reproduce GSW Figure 2: par-yield curve with actual and predicted security yields
if HAS_CRSP:
    fig2_date = pd.Timestamp("2006-05-09")
    maturities = list(range(1, 31))
    par_yields = [df_all.loc[fig2_date, f"SVENPY{m:02d}"] for m in maturities]
    scatter = gp.actual_vs_predicted_yields(
        fig2_date,
        df_daily,
        gp.gsw_estimation_sample(df_info, fig2_date),
        df_all.loc[fig2_date],
    ).dropna()
    error_bp = 100 * (scatter["actual_yield"] - scatter["predicted_yield"])
    print(f"{len(scatter)} securities; RMS of actual minus predicted yield: "
          f"{(error_bp**2).mean() ** 0.5:.1f} basis points")

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(scatter["maturity_years"], scatter["actual_yield"],
               facecolors="none", edgecolors="b", s=45, label="Actual Yield")
    ax.scatter(scatter["maturity_years"], scatter["predicted_yield"],
               marker="x", c="b", s=30, label="Predicted Yield")
    ax.plot(maturities, par_yields, "b-", linewidth=1.5, label="Par Yield")
    ax.set_title(f"Par Yield Curve on {fig2_date:%B %d, %Y}", fontsize=14)
    ax.set_xlabel("Maturity in Years")
    ax.set_ylabel("Yield (%, coupon-equivalent)")
    ax.set_xlim(0, 30)
    ax.legend(loc="lower right")
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()
else:
    print(MISSING_NOTE)

# %% [markdown]
# ## Figure 6

# %% [markdown]
# For reference, figure_6.png:
#
# ![Figure 6](../assets/figure_6.png)

# %% [markdown]
# Same construction as Figure 2, on May 24, 2005 (par line + per-security actual and
# predicted yields for the paper's estimation sample, with CRSP's dated date as the
# issue date and CRSP prices instead of the New York Fed quotes the paper used). In the
# paper this date illustrates a cheapest-to-deliver premium: securities near ~7 years
# trade rich (actual yield sitting below the fitted curve). The label marks the note
# maturing on August 15, 2012, as in the paper.

# %%
# Reproduce GSW Figure 6: par-yield curve with actual and predicted security yields
if HAS_CRSP:
    fig6_date = pd.Timestamp("2005-05-24")
    maturities = list(range(1, 31))
    par_yields = [df_all.loc[fig6_date, f"SVENPY{m:02d}"] for m in maturities]
    scatter = gp.actual_vs_predicted_yields(
        fig6_date,
        df_daily,
        gp.gsw_estimation_sample(df_info, fig6_date),
        df_all.loc[fig6_date],
    ).dropna()
    error_bp = 100 * (scatter["actual_yield"] - scatter["predicted_yield"])
    print(f"{len(scatter)} securities; RMS of actual minus predicted yield: "
          f"{(error_bp**2).mean() ** 0.5:.1f} basis points")

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(scatter["maturity_years"], scatter["actual_yield"],
               facecolors="none", edgecolors="b", s=45, label="Actual Yield")
    ax.scatter(scatter["maturity_years"], scatter["predicted_yield"],
               marker="x", c="b", s=30, label="Predicted Yield")
    ax.plot(maturities, par_yields, "b-", linewidth=1.5, label="Par Yield")
    years_to_2012 = (pd.Timestamp("2012-08-15") - fig6_date).days / 365.25
    ctd = scatter.loc[(scatter["maturity_years"] - years_to_2012).abs().idxmin()]
    ax.annotate("15-Aug-2012", (ctd["maturity_years"], ctd["actual_yield"]),
                xytext=(8, -4), textcoords="offset points")
    ax.set_title(f"Par Yield Curve on {fig6_date:%B %d, %Y}", fontsize=14)
    ax.set_xlabel("Maturity in Years")
    ax.set_ylabel("Yield (%, coupon-equivalent)")
    ax.set_xlim(0, 30)
    ax.legend(loc="lower right")
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()
else:
    print(MISSING_NOTE)
