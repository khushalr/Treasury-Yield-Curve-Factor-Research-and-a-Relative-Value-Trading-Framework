# Tenor • local Treasury research

The interactive report contains its market snapshot, charts and calculators. Open `reports/Tenor.html` in a desktop browser. An exported HTML file works offline and does not check the internet. The Python pipeline refreshes inputs and rebuilds this file. Reload an already open browser tab after a refresh.

## Start on macOS

In the extracted project directory, use Python 3.11 or 3.12. No API credentials are needed for the three public data feeds.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m scripts.dashboard --watch --open
```

Watch mode fetches immediately, then at 6:30 p.m. New York time on weekdays while the command is running. It retries failures after 30 minutes. Keep the machine awake and the terminal open for scheduled updates. A weekday holiday may return the previous session. Stop with Ctrl+C. No login item or cloud task is installed.

For a one-time update use `python -m scripts.dashboard --refresh --open`. To rebuild offline from the most recent validated local data run `python -m scripts.dashboard --open`. For downloads alone, use `python -m scripts.market_data`.

## Phase 7 • Inputs and storage

| Feed | Use |
| --- | --- |
| [Treasury daily XML](https://home.treasury.gov/treasury-daily-interest-rate-xml-feed) | Four calendar years of par rates from 6M through 30Y for semiannual bootstrapping |
| [Fed GSW](https://www.federalreserve.gov/data/nominal-yield-curve.htm) | Nominal fitted zero curves using the published parameters |
| [TreasuryDirect note auctions](https://www.treasurydirect.gov/TA_WS/securities/search?format=json&type=Note) | Dated CUSIP, coupon, maturity and issue terms for fixed-rate notes |
| Independent quotes | Optional attributed bid/ask CSV provided by your broker or data source |

Each refresh stages a separate local directory under `market/`. It checks the rate grid, history, dates, parameter reconstruction and auction coverage before replacing the `LATEST` pointer. It rejects data older than seven calendar days for CMT, sixteen for GSW and forty-five for the latest original note issue. These are operational thresholds. The retrieval timestamp records when this copy was collected. It cannot establish historical availability. Older vintages remain on disk, around 17 MB per refresh. Keep one writer per root. The dashboard is also published by atomic file replacement. Inspect the terminal if a feed fails. An earlier report keeps its original observation dates.

Use the current vintage from the command line on macOS as follows.

```sh
v="market/$(cat market/LATEST)"
python -m scripts.bonds risk --catalog "$v/notes.json" --cmt "$v/cmt.csv" \
  --as-of "$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["dates"]["cmt"])' "$v/manifest.json")" \
  --cusip 91282CJJ1 --face 10000
```

### Optional quotes

Export a CSV with one row per active note. Use decimal clean prices per $100 and the exact observation date. The scanner checks date, CUSIP, source and price consistency. It cannot verify the provider's identity. An illustrative row follows.

```csv
as_of,cusip,bid_clean,ask_clean,source
2026-12-24,91282CJJ1,97.50,97.55,Invented example
```

For a local, temporary scan, open **Relative value**, choose the matching source and observation, then import the file. Use a single line per row. Reloading removes browser imports. For repeat ingestion, have your data provider replace a local file and run the following command.

```sh
python -m scripts.dashboard --watch --quotes quotes/latest.csv
```

This option requires quotes matching the latest **CMT** session. A stale quote file blocks that refresh. Remove the option to refresh public data independently. A report built with this option embeds quote-derived rows and attribution. Keep it private. The public feeds supply no dealer bid/ask. The practice scan uses invented quotes on a fixed example date.

## Phase 8 • Views

- **Yield curve** compares any of the last 252 sessions against 1, 5, 21, 63 or 252 earlier observations. Choose par or zero rates on CMT. GSW uses zero rates. Switching sources resets the date to the newest available session. The simple 7Y fly is 2 × 7Y − 5Y − 10Y. Tenor positions are categorical. All rates are annualized.
- **Bond pricing** accepts active Treasury notes and a face amount. Inspect model prices, yields, dollar sensitivity, maturity-specific durations and discounted cash flows.
- **Scenarios** reprices parallel moves and twists with the slider. Six PCA shocks use 252 prior changes in continuous zero rates. Each uses its own volatility. No future observation enters that window.
- **Relative value** compares model clean prices with quoted midpoints and spread boundaries.
- **Credit lab** models hypothetical semiannual bullet debt under 30E/360 accrual. Price from a Z-spread, solve for it, or specify hazard and recovery as a separate scenario.

Export CSV saves the main table for the selected view. Values are model outputs. The [analytics guide](BOND_ANALYTICS.md) explains limitations including simplified settlement and discounting, model uncertainty and the distinction between research and executable pricing. Historical PCA inputs can be revised. This dashboard does not reconstruct point-in-time trading returns or route orders.

## Hosted version

[Open the public dashboard](https://tenor-treasury.knowinghull8.chatgpt.site). The browser reads `snapshot.json` from the `tenor-data` branch on load. If that read fails, a banner identifies the embedded fallback. Imported quote files stay in the browser. The public build rejects private quote inputs. Reload the dashboard to pick up updated data.

The Tenor daily market snapshot workflow runs on main after a relevant push, on manual dispatch, and at 18:30 America/Toronto on weekdays. GitHub may delay scheduled starts. The build job has read access. A separate job with write access publishes only the validated JSON on the data branch. A failed download, data regression or test failure leaves the previous public snapshot available. Check the Actions history for the actual refresh time. No data updates require a new website deployment.

To reproduce the hosted page, run `python -m scripts.market_data` and `python -m scripts.hosted_dashboard`. Publish only the generated `reports/hosted/index.html` after UI changes. The portable dashboard command described above remains offline by design.
