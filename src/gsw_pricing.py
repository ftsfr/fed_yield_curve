"""Price CRSP Treasury securities off the GSW/Svensson curve.

Pure pricing helpers used by the CRSP notebook to reproduce GSW (2007)
Figures 2 and 6: for each coupon-bearing security in the paper's estimation
sample on a given date (`gsw_estimation_sample`), we compute an *actual* yield
(from its market price) and a *predicted* yield (from the published Svensson
parameters), both as bond-equivalent (semiannual) yields so they are directly
comparable. Nothing is estimated here: the curve is the one the Fed publishes.

CRSP's own `tdyld` is on another basis. It is a daily, continuously compounded
yield: with y the bond-equivalent yield in percent, `tdyld * 365 * 100` is about
`200 * ln(1 + y / 200)`.

The Svensson pricing functions are adapted from the sibling `crsp_treasury`
pipeline's `calc_gsw_prices.py`.

Reference:
    Gurkaynak, Refet S., Brian Sack, and Jonathan H. Wright.
    "The US Treasury yield curve: 1961 to the present."
    Journal of Monetary Economics 54, no. 8 (2007): 2291-2304.
    Page numbers below are those of the working paper, FEDS 2006-28.
"""

import numpy as np
import pandas as pd
from scipy.optimize import brentq

# Longest maturity GSW report, by first date (p. 19): the curve is not
# extrapolated beyond the securities that were outstanding.
MAX_MATURITY_FROM = {
    "1961-06-14": 7,
    "1971-08-16": 10,
    "1971-11-15": 15,
    "1981-07-02": 20,
    "1985-11-25": 30,
}

# Original terms (years) whose two latest issues GSW leave out (p. 17).
ON_THE_RUN_TERMS = np.array([2, 3, 4, 5, 7, 10, 20, 30])


def svensson_spot(maturities, params):
    """Nelson-Siegel-Svensson continuously-compounded zero-coupon yield (decimals).

    params = (tau1, tau2, beta1, beta2, beta3, beta4) with betas in decimal form.
    """
    tau1, tau2, beta1, beta2, beta3, beta4 = params
    t = np.asarray(maturities, dtype=np.float64)
    tau1_term = (1 - np.exp(-t / tau1)) / (t / tau1)
    tau2_term = (1 - np.exp(-t / tau2)) / (t / tau2)
    return (
        beta1
        + beta2 * tau1_term
        + beta3 * (tau1_term - np.exp(-t / tau1))
        + beta4 * (tau2_term - np.exp(-t / tau2))
    )


def svensson_discount(maturities, params):
    """Discount factors d(t) = exp(-y(t) * t) from Svensson spot rates."""
    t = np.asarray(maturities, dtype=np.float64)
    return np.exp(-svensson_spot(t, params) * t)


def extract_params_from_fed_row(fed_row):
    """Convert a Fed params row (BETA0-3 in %, TAU1-2 in years) to model params.

    Returns (tau1, tau2, beta1, beta2, beta3, beta4) with betas in decimals.
    """
    return (
        fed_row["TAU1"],
        fed_row["TAU2"],
        fed_row["BETA0"] / 100,
        fed_row["BETA1"] / 100,
        fed_row["BETA2"] / 100,
        fed_row["BETA3"] / 100,
    )


def get_coupon_dates(quote_date, maturity_date):
    """Semiannual coupon dates strictly after quote_date through maturity_date.

    Each date is counted back from maturity. A security that matures on the last
    day of a month pays its coupons on the last day of the month.
    """
    quote_date = pd.to_datetime(quote_date)
    maturity_date = pd.to_datetime(maturity_date)
    dates = []
    date = maturity_date
    while date > quote_date:
        dates.append(date)
        date = maturity_date - pd.DateOffset(months=6 * len(dates))
        if maturity_date.is_month_end:
            date += pd.offsets.MonthEnd(0)
    return pd.DatetimeIndex(dates[::-1]) if dates else None


def build_cashflows_for_date(df_date):
    """Cashflow matrix (rows = bonds, cols = payment dates) for one quote date.

    df_date must have columns caldt, tmatdt, tcouprt. Coupon = tcouprt/2 per $100
    face; principal = 100 at maturity.
    """
    quote_date = df_date["caldt"].iloc[0]
    all_dates = set()
    bond_info = {}
    for idx, row in df_date.iterrows():
        mat = row["tmatdt"]
        coupon_dates = get_coupon_dates(quote_date, mat)
        bond_info[idx] = (coupon_dates, row["tcouprt"], mat)
        if coupon_dates is not None:
            all_dates.update(coupon_dates)
        all_dates.add(mat)
    if not all_dates:
        return pd.DataFrame()
    all_dates = sorted(all_dates)
    CF = pd.DataFrame(0.0, index=df_date.index, columns=all_dates)
    for idx, (coupon_dates, coupon_rate, maturity) in bond_info.items():
        if coupon_dates is not None:
            for d in coupon_dates:
                if d in CF.columns:
                    CF.loc[idx, d] = coupon_rate / 2
        CF.loc[idx, maturity] += 100
    return CF.loc[:, (CF != 0).any()]


def bond_equiv_ytm(cashflows_vec, times, dirty_price):
    """Bond-equivalent (semiannual) YTM matching sum(CF/(1+y/2)^(2t)) = dirty_price."""
    if dirty_price is None or dirty_price <= 0 or len(cashflows_vec) == 0:
        return np.nan
    mask = cashflows_vec != 0
    cf, t = cashflows_vec[mask], times[mask]
    if len(cf) == 0:
        return np.nan

    def price_error(y):
        return np.sum(cf / (1 + y / 2) ** (2 * t)) - dirty_price

    for lo, hi in ((-0.05, 0.50), (-0.10, 1.00)):
        try:
            return brentq(price_error, lo, hi, xtol=1e-10, maxiter=200)
        except ValueError:
            continue
    return np.nan


def original_term(df_info):
    """Original term in years: the nearest of ON_THE_RUN_TERMS, else NaN.

    Terms are not exact in the data (a 30-year bond can have 30.5 years from its
    dated date to maturity). Terms more than a year from any on the list, such as
    the 15-year bonds sold until 1980, get NaN.
    """
    years = (df_info["tmatdt"] - df_info["tdatdt"]).dt.days.to_numpy() / 365.25
    gap = np.abs(years[:, None] - ON_THE_RUN_TERMS)
    term = np.where(gap.min(axis=1) <= 1, ON_THE_RUN_TERMS[gap.argmin(axis=1)], np.nan)
    return pd.Series(term, index=df_info.index)


def gsw_estimation_sample(df_info, quote_date):
    """Issues GSW would use to fit the curve on quote_date (pp. 17-18).

    From the notes and bonds in the CRSP issue table (itype 1 and 2: no bills, no
    callable issues, no TIPS), keep those already issued and leave out:

    - less than three months to maturity;
    - 20-year bonds, from 2 January 1996;
    - the two latest issues of each term in ON_THE_RUN_TERMS, if issued in 1980
      or later (the on-the-run and first off-the-run issues).

    CRSP's dated date (tdatdt) stands in for the issue date. Not applied: the
    1995 phase-out of the weights on 20-year bonds, the paper's ad hoc exclusions,
    and flower bonds, because CRSP's flower-bond flag is not in our pull (none was
    outstanding on the dates used here).

    Pass the whole issue table: the latest issues are ranked within it.
    """
    quote_date = pd.to_datetime(quote_date)
    info = df_info[df_info["tdatdt"] <= quote_date]
    term = original_term(info)
    # 1 = latest issue of its term (NaN where the term is not on the list)
    recency = info["tdatdt"].groupby(term).rank(method="first", ascending=False)

    too_short = info["tmatdt"] < quote_date + pd.DateOffset(months=3)
    old_20_year = (term == 20) & (quote_date >= pd.Timestamp("1996-01-02"))
    on_the_run = (recency <= 2) & (info["tdatdt"] >= pd.Timestamp("1980-01-01"))
    return info[~(too_short | old_20_year | on_the_run)]


def actual_vs_predicted_yields(quote_date, df_daily, df_info, fed_row):
    """Per-security actual and predicted yields for one date, for GSW Fig 2/6.

    Parameters
    ----------
    quote_date : pd.Timestamp
        The cross-section date.
    df_daily : pd.DataFrame
        CRSP daily quotes; needs kytreasno, caldt, and a dirty price. Accepts
        either a precomputed ``price_dirty`` column or ``tdbid``/``tdask``/
        ``tdaccint`` to build it.
    df_info : pd.DataFrame
        CRSP issue table; needs kytreasno, tmatdt, tcouprt, itype. Only the
        issues in it are priced: pass ``gsw_estimation_sample(...)`` for the
        paper's sample, or the whole table for every note and bond quoted.
    fed_row : pd.Series
        Fed params row (BETA0-3, TAU1-2) for ``quote_date``.

    Returns
    -------
    pd.DataFrame
        Columns maturity_years, actual_yield, predicted_yield (yields in percent),
        one priceable coupon security per row.
    """
    day = df_daily[df_daily["caldt"] == quote_date].copy()
    if "price_dirty" not in day.columns:
        day["price_dirty"] = (
            (day["tdbid"] + day["tdask"]) / 2.0 + day["tdaccint"].fillna(0)
        )
    day = day.merge(
        df_info[["kytreasno", "tmatdt", "tcouprt", "itype"]], on="kytreasno", how="left"
    )

    # Priceable coupon-bearing notes/bonds with a valid quote and future maturity
    day = day[
        day["itype"].isin([1, 2])
        & (day["tcouprt"] > 0)
        & (day["tmatdt"] > quote_date)
        & (day["price_dirty"] > 0)
    ].reset_index(drop=True)
    if day.empty:
        return pd.DataFrame(
            columns=["maturity_years", "actual_yield", "predicted_yield"]
        )

    day["caldt"] = quote_date
    params = extract_params_from_fed_row(fed_row)

    CF = build_cashflows_for_date(day)
    times = np.array([(d - quote_date).days / 365.25 for d in CF.columns])
    times = np.maximum(times, 1e-6)
    disc = svensson_discount(times, params)
    predicted_dirty = CF.values @ disc  # model-implied dirty price per bond

    out = []
    cf_values = CF.values
    for i, idx in enumerate(CF.index):
        cf = cf_values[i]
        actual = bond_equiv_ytm(cf, times, day.loc[idx, "price_dirty"])
        predicted = bond_equiv_ytm(cf, times, predicted_dirty[i])
        out.append(
            {
                "maturity_years": (day.loc[idx, "tmatdt"] - quote_date).days / 365.25,
                "actual_yield": actual * 100,
                "predicted_yield": predicted * 100,
            }
        )
    return pd.DataFrame(out)
