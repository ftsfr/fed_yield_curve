"""Verify the pipeline output against Gurkaynak, Sack & Wright (2007).

Four groups of checks. Those that need a file in _data/ are skipped when it is
absent; none needs a data pull, and only the last needs licensed data.

1. Curve formulas. The Fed publishes both the fitted Svensson parameters (BETA0-3,
   TAU1-2) and the yields they imply. We recompute the zero-coupon yields on every
   date, and the par yields, which only match if SVENY is read as continuously
   compounded.
2. The FTSFR file: the same numbers as the wide file, at the maturities GSW report.
3. Coupon schedules and the paper's estimation sample, on made-up securities.
4. ``test_gsw_fit_quality`` (needs CRSP): the published curve prices the paper's
   estimation sample to within a few basis points.

Reference:
    Gurkaynak, Sack & Wright, "The US Treasury yield curve: 1961 to the
    present," Journal of Monetary Economics 54, no. 8 (2007): 2291-2304.
"""

import numpy as np
import pandas as pd
import pytest

from pull_fed_yield_curve import DATA_DIR
from gsw_pricing import (
    MAX_MATURITY_FROM,
    actual_vs_predicted_yields,
    extract_params_from_fed_row,
    get_coupon_dates,
    gsw_estimation_sample,
    svensson_spot,
)

# The published yields are rounded to 4 decimals. The largest gap on any date is
# about 4e-4 pp (0.04 bp).
ROUNDTRIP_TOL_PP = 1e-3

# RMS of actual minus predicted yield on the paper's sample: 3.6 bp on 2005-05-24
# and 3.8 bp on 2006-05-09. On every quoted note and bond it is 5.8 and 12.0 bp.
FIT_RMS_TOL_BP = 5.0

# Cross-section dates used for the GSW figure reproductions (Fig 6 / Fig 2).
GSW_DATES = ["2005-05-24", "2006-05-09"]

TENORS = np.arange(1, 31)
SVENY = [f"SVENY{n:02d}" for n in TENORS]
SVENPY = [f"SVENPY{n:02d}" for n in TENORS]

FED_ALL = DATA_DIR / "fed_yield_curve_all.parquet"
FED_WIDE = DATA_DIR / "fed_yield_curve.parquet"
FTSFR_LONG = DATA_DIR / "ftsfr_treas_yield_curve_zero_coupon.parquet"
CRSP_INFO = DATA_DIR / "CRSP_TFZ_INFO.parquet"
CRSP_DAILY = DATA_DIR / "CRSP_TFZ_DAILY.parquet"


def _read(path):
    if not path.exists():
        pytest.skip(f"{path.name} not built yet")
    return pd.read_parquet(path)


def _params(df):
    """Svensson parameters as (dates x 1) arrays, to broadcast over maturities."""
    return tuple(np.asarray(p)[:, None] for p in extract_params_from_fed_row(df))


# --- 1. Curve formulas -------------------------------------------------------


def test_svensson_roundtrip():
    """Recomputed SVENY01-30 match the published ones on every date."""
    df = _read(FED_ALL).dropna(subset=["SVENY01"])
    assert df.index.min() < pd.Timestamp("1980-01-01"), "no Nelson-Siegel dates"

    recomputed = svensson_spot(TENORS, _params(df)) * 100  # decimals -> percent
    published = df[SVENY].to_numpy()
    has_yield = ~np.isnan(published)
    np.testing.assert_allclose(
        recomputed[has_yield], published[has_yield], rtol=0, atol=ROUNDTRIP_TOL_PP
    )


def test_zero_yields_are_continuously_compounded():
    """Par yields (paper's Eq. 7) match SVENPY only with continuous compounding."""
    df = _read(FED_ALL).dropna(subset=["SVENPY30"])
    # On this date the file's par yields differ from its own parameters (README).
    df = df.drop(pd.Timestamp("2011-08-03"), errors="ignore")

    t = np.arange(1, 61) / 2
    zero = svensson_spot(t, _params(df))

    def par_yield_error(discount):
        par = 200 * (1 - discount[:, 1::2]) / discount.cumsum(axis=1)[:, 1::2]
        return np.abs(par - df[SVENPY].to_numpy()).max()

    assert par_yield_error(np.exp(-zero * t)) < ROUNDTRIP_TOL_PP
    semiannual = (1 + zero / 2) ** (-2 * t)
    assert par_yield_error(semiannual) > 100 * ROUNDTRIP_TOL_PP


def test_nelson_siegel_before_1980():
    """Before 1980 BETA3 is zero and TAU2 holds the code -999.99."""
    df = _read(FED_ALL).dropna(subset=["BETA0"])
    before = df.index < "1980-01-01"
    assert (df.loc[before, "BETA3"] == 0).all()
    assert (df.loc[before, "TAU2"] == -999.99).all()
    assert (df.loc[~before, "TAU2"] > 0).all()


# --- 2. The FTSFR file -------------------------------------------------------


def test_long_file_equals_wide_file():
    long = _read(FTSFR_LONG)
    wide = _read(FED_WIDE)
    assert list(long.columns) == ["unique_id", "ds", "y"]
    assert not long.duplicated(["unique_id", "ds"]).any()
    pd.testing.assert_frame_equal(
        long.pivot(index="ds", columns="unique_id", values="y"),
        wide.dropna(how="all"),
        check_names=False,
        check_exact=True,
    )


def test_first_date_of_each_maturity():
    """Each maturity starts on the date the paper gives (p. 19)."""
    first = _read(FTSFR_LONG).groupby("unique_id")["ds"].min()
    for n in TENORS:
        expected = min(d for d, longest in MAX_MATURITY_FROM.items() if longest >= n)
        assert first[f"SVENY{n:02d}"] == pd.Timestamp(expected)


# --- 3. Coupon schedules and the estimation sample ---------------------------


@pytest.mark.parametrize(
    "quote_date, maturity, expected",
    [
        # Month-end maturity: coupons stay at month-end, also after February
        (
            "2006-05-09",
            "2008-08-31",
            ["2006-08-31", "2007-02-28", "2007-08-31", "2008-02-29", "2008-08-31"],
        ),
        # The coupon paid the day after the quote is not lost
        (
            "2012-10-30",
            "2014-04-30",
            ["2012-10-31", "2013-04-30", "2013-10-31", "2014-04-30"],
        ),
        # Mid-month maturity; a coupon paid on the quote date is not counted
        ("2006-05-15", "2007-05-15", ["2006-11-15", "2007-05-15"]),
    ],
)
def test_coupon_dates(quote_date, maturity, expected):
    assert list(get_coupon_dates(quote_date, maturity)) == list(
        pd.to_datetime(expected)
    )


def _issues(rows):
    info = pd.DataFrame(rows, columns=["kytreasno", "tdatdt", "tmatdt"])
    info["tdatdt"] = pd.to_datetime(info["tdatdt"])
    info["tmatdt"] = pd.to_datetime(info["tmatdt"])
    return info


def test_estimation_sample_exclusions():
    info = _issues(
        [
            ("10y third", "2005-08-15", "2015-08-15"),
            ("10y second", "2005-11-15", "2015-11-15"),
            ("10y latest", "2006-02-15", "2016-02-15"),
            ("10y not issued yet", "2006-05-15", "2016-05-15"),
            ("30y third", "1998-11-15", "2028-11-15"),
            ("30y second, 30.5 years", "1999-11-15", "2030-05-15"),
            ("30y latest", "2006-02-15", "2036-02-15"),
            ("2y matured", "2004-02-29", "2006-02-28"),
            ("2y under 3 months", "2004-07-31", "2006-07-31"),
            ("2y exactly 3 months", "2004-08-09", "2006-08-09"),
            ("2y second", "2006-03-31", "2008-03-31"),
            ("2y latest", "2006-04-30", "2008-04-30"),
        ]
    )
    kept = gsw_estimation_sample(info, "2006-05-09")["kytreasno"]
    assert set(kept) == {"10y third", "30y third", "2y exactly 3 months"}


def test_estimation_sample_date_rules():
    """20-year bonds leave in 1996; on-the-run issues count from 1980."""
    info = _issues(
        [
            ("20y a", "1984-01-15", "2004-02-15"),
            ("20y b", "1985-01-15", "2005-02-15"),
            ("20y c", "1986-01-15", "2006-02-15"),
            ("7y 1978", "1978-02-15", "1985-02-15"),
            ("7y 1979", "1979-02-15", "1986-02-15"),
            ("15y 1980", "1980-10-14", "1995-11-15"),
        ]
    )

    def kept(date):
        return set(gsw_estimation_sample(info, date)["kytreasno"])

    assert kept("1979-06-01") == {"7y 1978", "7y 1979"}
    # 15 years is not one of the paper's on-the-run terms
    assert kept("1981-01-05") == {"7y 1978", "7y 1979", "15y 1980"}
    assert kept("1995-06-01") == {"20y a", "15y 1980"}
    assert kept("1996-01-02") == set()


# --- 4. Fit to market prices -------------------------------------------------


@pytest.mark.skipif(
    not (CRSP_DAILY.exists() and CRSP_INFO.exists()),
    reason="CRSP data absent; run `doit pull:crsp_treasury` (needs WRDS)",
)
@pytest.mark.parametrize("quote_date", GSW_DATES)
def test_gsw_fit_quality(quote_date):
    """Actual minus predicted yield, RMS, on the paper's estimation sample."""
    df = _read(FED_ALL)
    qd = pd.Timestamp(quote_date)
    sample = gsw_estimation_sample(pd.read_parquet(CRSP_INFO), qd)

    res = actual_vs_predicted_yields(
        qd, pd.read_parquet(CRSP_DAILY), sample, df.loc[qd]
    )
    diff = res["actual_yield"] - res["predicted_yield"]
    assert diff.notna().all()
    assert len(diff) > 100, f"too few priced securities on {quote_date}: {len(diff)}"

    rms_bp = np.sqrt((diff**2).mean()) * 100
    assert rms_bp < FIT_RMS_TOL_BP, (
        f"{quote_date}: actual-vs-predicted RMS {rms_bp:.1f} bp "
        f"exceeds {FIT_RMS_TOL_BP} bp"
    )
