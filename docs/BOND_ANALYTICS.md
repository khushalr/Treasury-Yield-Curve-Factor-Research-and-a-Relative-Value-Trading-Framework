# Bond valuation and risk

Run these commands from the project root in Python 3.11 or 3.12. All reports are JSON on stdout. Use a valuation date present in the chosen CSV. The valuation date doubles as settlement. The project uses regular semiannual fixed coupons, unadjusted contractual dates, ACT/365.25 discount times, USD face amounts and prices per $100. It does not model holidays, settlement lag, odd coupons, floating rates, inflation, embedded options or execution.

```sh
python -m pip install -r requirements-dev.txt
python -m scripts.bonds price --as-of 2026-10-23 --cusip 91282CJJ1 --face 1000
python -m pytest -q
```

The example uses a [4.5% Treasury maturing November 15, 2033](https://www.treasurydirect.gov/instit/annceresult/press/preanre/2023/R_20231211_3.pdf). The included Fed snapshot gives approximately $977.31 clean, $19.69 accrued and $996.99 dirty on $1,000 face. Totals use unrounded amounts. This is a model valuation. Market quotes are a separate input.

## Phase 1 • Choose the curve

- The default is `--fed feds200628.csv`. The model evaluates the Fed's [GSW equation 22](https://www.federalreserve.gov/pubs/feds/2006/200628/index.html) at every cash flow. BETA0–3 are percentage points. TAU1–2 are years. Early rows with BETA3 equal to zero use Nelson–Siegel. The [Fed series](https://www.federalreserve.gov/data/nominal-yield-curve.htm) is generally updated weekly and may be revised. Observations before the publication date would not have been available in real time.
- For a daily benchmark, supply `--cmt daily.csv` instead. Download the [Treasury daily par yield curve CSV](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve). Required columns are Date (MM/DD/YYYY or YYYY-MM-DD), 6 Mo, 1 Yr, 2 Yr, 3 Yr, 5 Yr, 7 Yr, 10 Yr, 20 Yr and 30 Yr. Enter rates as percentages. Missing required rates fail the run. No download or background refresh is performed.
- The CMT approximation linearly fills semiannual **par** coupons, then solves each discount factor as `D[n] = (1 - c[n] * sum(D[1:n])) / (1 + c[n])` using prior factors and half the annual coupon in decimal units. It interpolates log discounts and holds the six-month zero flat at shorter terms. Sub-six-month quotes are ignored. This cannot reproduce Treasury's internal fit to individual instruments. Its benchmark securities also differ from the Fed sample.
- Both paths output continuous decimal spot rates. Model maturities are capped near 30 years. The short end and historically unsupported long tenors can be model extrapolations. The original PCA backtest and FedInvest study retain their existing inputs and methods. The separate cash paper runner accepts `--curve-model svensson` while its default remains `linear` for reproduction.

## Phase 2 • Price another Treasury

The single built-in identifier is for the walkthrough. To look up other notes, run the existing auction downloader with network access. Supply the same dated file to price, risk, scenario or scan.

```sh
python -m scripts.fetch_treasury_auctions --as-of 2026-10-23 --output data/notes.json
python -m scripts.bonds price --as-of 2026-10-23 --catalog data/notes.json --cusip 91282CJJ1 --face 10000
```

The downloader covers notes. A local catalog may also contain nominal fixed-rate Bond records with the same fields as [the example](../examples/bonds/auctions.json). Exclude TIPS, callable bonds and other structures. Use clean prices to compare quotes and dirty values to measure the amount including accrued interest. Treasury accrual and yield calculations use the project's approximate ACT/ACT coupon periods and semiannual yield convention.

## Phase 3 • Measure risk

```sh
python -m scripts.bonds risk --as-of 2026-10-23 --cusip 91282CJJ1 --face 1000
```

Macaulay and modified durations use the implied yield to maturity. YTM DV01 bumps that semiannual yield. Curve DV01 bumps all continuous zero rates. Both give positive dollar sensitivity for a conventional long Treasury. Effective duration and convexity use dirty-price central differences at ±1 bp. Each key rate uses a triangular shift on the 1/2/3/5/7/10/20/30-year grid, held flat beyond the outer keys. Key durations sum approximately to effective duration.

## Phase 4 • Reprice scenarios

```sh
python -m scripts.bonds scenario --as-of 2026-10-23 --cusip 91282CJJ1 --bp 25 --window 252
```

The four deterministic shifts are parallel up/down and opposite twists with a zero shift at 7 years and opposite endpoints at 1 and 30 years. The six PCA shifts are ±1 sample standard deviation along each of the first three principal components of prior changes in zero rates in bp. The largest absolute loading is oriented positive. Each report includes actual shifts and the training interval. The window requires one more prior level than differences. Use `--no-pca` with a single daily snapshot. These are instantaneous changes in model value, excluding carry, financing and transaction costs.

## Phase 5 • Scan a quote file

```sh
python -m scripts.bonds scan --as-of 2026-10-23 --catalog examples/bonds/auctions.json --quotes examples/bonds/quotes.csv
```

The shipped inputs are invented examples. Replace them with your own matched catalog and same-day independent bid/ask data. The [quote CSV](../examples/bonds/quotes.csv) needs as_of, cusip, bid_clean, ask_clean and source. Use decimal price points per $100. Each quote must match a catalog entry. The scan covers the quoted subset and rejects missing terms, duplicate CUSIPs, crossed quotes and date mismatches. Source text cannot establish quote authenticity.

Rank is by absolute (model clean minus midpoint) divided by mid-yield DV01 per $100. The signed value is an approximate yield-equivalent gap. Positive means cheap relative to the curve. The spread-adjusted column uses the closest bid/ask boundary, or zero inside the spread. Liquidity, repo, model fit and timing can explain a residual. No orders are generated.

## Phase 6 • Corporate bullets

These examples use hypothetical regular semiannual corporate debt. Specify the contractual accrual basis with `--day-count 30e-360` (default, European) or `--day-count act-act`. Verify the basis against the issue terms. US 30/360 and other conventions are unsupported.

```sh
python -m scripts.bonds corporate --as-of 2026-10-23 --issued 2024-01-15 --maturity 2031-01-15 --coupon 5 --z-bp 150
python -m scripts.bonds corporate --as-of 2026-10-23 --issued 2024-01-15 --maturity 2031-01-15 --coupon 5 --clean 95.06308283
python -m scripts.bonds corporate --as-of 2026-10-23 --issued 2024-01-15 --maturity 2031-01-15 --coupon 5 --hazard-pct 2 --recovery-pct 40
```

The first command adds a constant 150 bp to all continuous spot rates. The second solves the inverse by bisection, recovering approximately 150 bp. Spread DV01 is in USD. A Z-spread can include liquidity and other premia.

The third command is an independent credit sensitivity. Survival to time t equals exp(−0.02t). Surviving payments are probability weighted. Default during each interval pays 40% of par on the next payment date with no accrued coupon. Hazard and recovery are assumptions supplied by the user. The reported cumulative probability is model-implied under that assumption. No issuer calibration, rating feed, live OAS or credit recommendation is provided.
