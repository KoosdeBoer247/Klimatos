# Klimatos.ClimateShift

Standalone, console-executable climate-shift analysis tool for any city.
Fetches real ERA5 hourly weather (via Open-Meteo), derives thermal indices
(WBGT, UTCI, wet-bulb), and analyses how they are shifting over time.

## Quick start

```bash
pip install -r requirements.txt
python Klimatos_ClimateShift.py
```

Answers a few console prompts (city, whether to apply the urban-heat-island
correction, and — if you want the event-window/EHS modules — a recurring
event's name/date/time/duration), then runs unattended. Takes a few minutes
to a few tens of minutes depending on the year range and which optional
modules are enabled (see CONFIG at the top of the script).

Everything writes into the working directory: a set of `.png` plots and one
`.xlsx` workbook with a sheet per analysis.

## What it does

- **Annual maxima** of T_air, wet-bulb temperature, WBGT and UTCI, in sliding
  30-year windows, with GEV and Normal return-period fits, trend plots (with
  a naive linear projection), QQ plots, and standardized-anomaly comparisons.
- **Warming stripes** ("streepjescode") — one coloured bar per year, colour =
  anomaly vs. a 1951-1980 baseline; a non-technical, axis-free view of the
  same signal.
- **Event window** — for a fixed annual event (same calendar date/time every
  year), tracks the mean conditions during the event's own hours and
  projects them forward, kept separate from the annual-maxima analysis
  since it answers a different question ("is this date still defensible",
  not "how hot did it get that year").
- **Trend acceleration check** — tests whether the warming trend is one
  straight line or two lines with a slope change partway through (e.g. the
  well-documented European aerosol dimming/brightening transition around
  1980). Works for any city; the specific ~1980 timing is a Europe/North-
  America-specific prior, not a universal one — see the check's own
  docstring (`check_trend_acceleration()`) before assuming it applies
  elsewhere.
- **EHS evolution** *(optional, needs the HESTIA/PYROX files below)* —
  projects exertional-heat-stroke incidence for the event across future
  years, both as an absolute Falmouth-calibrated rate and as a ratio to the
  reference period, with a trend-uncertainty band and an earlier-start
  adaptation scenario (how much of the projected increase a simple start-time
  change removes).
- **Hospital-admissions ERF** and **heat-liveability** modules *(optional,
  need `HEATLim.py`)*.

## Files in this repo

| File | Required for |
|---|---|
| `Klimatos_ClimateShift.py` | Everything — the main script |
| `HEATLim.py` | Hospital-admissions ERF + heat-liveability modules |
| `klimatos_ehs_worker.py` | EHS-evolution module (parallel worker, no Streamlit imports) |
| `hestia_bridge.py`, `hestia_model.py`, `HESTIA_CVR_Module_v2.py`, `HESTIA_CVR_Console.py`, `HESTIA_ControlFailure_Module.py` | EHS-evolution module (the HESTIA physiology stack) |
| `individual_engine.py`, `uncertainty.py`, `Thermopoulos_Data_Engine.py` | Transitively required by the HESTIA stack above (not directly by Klimatos) |
| `requirements.txt` | pip dependencies |
| `test_new_modules.py`, `test_end_to_end.py`, `test_accel_e2e.py`, `test_rate_limit.py` | Fast sanity tests on synthetic/stubbed data (no API calls) — run these after any change, before a real multi-decade fetch |

If you only want the annual-maxima/warming-stripes/event-window/acceleration
analysis, `Klimatos_ClimateShift.py` + `requirements.txt` (minus the
`streamlit`/`pvlib`/`pythermalcomfort` block) is enough — the HESTIA import is
wrapped in a try/except and the script prints a note and continues without
the EHS module if those files aren't present.

## Making a test run fast (`TEST_MODE`)

A full run with the EHS module can take many hours. Set `TEST_MODE = True`
near the top of `Klimatos_ClimateShift.py` to shrink every cost driver at
once (roughly 8x fewer physiology runs, plus about half the fetch time), for
checking that a run completes and the output looks sane before committing to
a real one.

Runtime is driven by the number of *realisations*, not by how far ahead you
project — projecting to 2040 costs exactly the same as to 2035:

```
scenarios    = 2 + (4 if EHS_USE_SLOPE_BAND else 2) * len(EHS_TARGET_YEARS)
realisations = scenarios * len(EVENT_TREND_PERIOD) * (2*EVENT_DAY_WINDOW + 1)
```

The effective knobs, biggest win first: `EHS_TARGET_YEARS` (a linear factor),
`EHS_USE_SLOPE_BAND`, `EVENT_DAY_WINDOW`, then `ACCEL_N_BOOTSTRAP` and a
shorter `START_YEAR`/`REFERENCE_PERIOD` for the fetch.

**Two settings `TEST_MODE` deliberately leaves alone.** `EVENT_TREND_PERIOD`
looks like an obvious saving but is the one change that can silently invert
your result: over ~10 years the Theil-Sen slope is dominated by year-to-year
noise, and a slope of the wrong sign projects *cooling* into a warming
climate. `EHS_ENSEMBLE_N` is already at 5 and EHS was verified invariant to
it, so there is nothing to gain.

The script prints a rough cost estimate before the EHS run starts, and warns
if it is about to use only one worker on a multi-core machine (set
`EHS_MAX_WORKERS` explicitly in that case).

## Rate limiting and long runs

A full run fetches one calendar year of six hourly fields at a time, 45-75
times in a row. Open-Meteo weights its rate limits by data volume, so a burst
like that can start returning HTTP 429 partway through.

The script handles this in two layers:

- **Avoidance** — `REQUEST_PAUSE_S` (default 1.5 s) between year requests.
- **Recovery** — on a 429 it backs off exponentially (60 s, 120 s, 240 s...),
  honouring the server's `Retry-After` header when present, with a live
  countdown so a multi-minute wait is not mistaken for a hung script.

If a year still fails after all retries it is skipped, and the end of the
fetch loop prints an explicit **`!! N year(s) MISSING: 1990-1995`** summary.
Take that seriously: a gap inside the reference or trend period silently
weakens every statistic fitted on it. Nothing is cached, so simply re-running
later normally fills the gaps.

## Testing before a real run

```bash
python test_new_modules.py    # event-window extraction, 29-Feb safety, projection maths
python test_end_to_end.py     # full main() on synthetic data, checks all artefacts get written
python test_accel_e2e.py      # acceleration check wired into main(), known-breakpoint recovery
python test_rate_limit.py     # HTTP 429 backoff, Retry-After, give-up path (stubbed HTTP)
```

All four run without touching the network — three on synthetic weather, one
on a stubbed HTTP layer — and each finishes in well under a minute.

Note that `test_end_to_end.py` deliberately switches the EHS module off: it
is a wiring smoke test, and EHS runs thousands of physiology simulations
(covered by its own tests instead). Leaving it on turns a 30-second check
into an hour-long one.

## CONFIG

Everything you're likely to want to change lives in one CONFIG block at the
top of `Klimatos_ClimateShift.py`: year range, reference/baseline periods,
event name/date/time/duration, target years, ensemble size, and which
optional modules are switched on. Each setting has a comment explaining what
it does and why its default is what it is.
