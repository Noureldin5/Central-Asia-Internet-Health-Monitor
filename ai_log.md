# AI log

The course asks: which tool, what we asked, what changed or what we rejected, and at least 3 cases
where the AI was wrong. Add your own entries as you work; keep them honest and short.

| Date | Who | Tool | What we asked | What we used / changed / rejected | Was the AI wrong? |
|---|---|---|---|---|---|
| Dec 11 | Noureldin | Claude | Check the project plan against the real APIs | Changed: PeeringDB caching (rate limit), iptoasn dump instead of the old API, anycast caveat, unknown IXP count stored as NULL | No |
| Dec 11 | Noureldin | Claude | Build the first version of the whole project | Used as a starting point; we reviewed and re-ran every step | see below |
| Dec 20 | Noureldin | Claude | Review the untested project and run it on real data | Found and fixed 4 bugs (cases 6–9 below); removed the bonus anomaly task and the practice-data generator to keep the project small | Yes, cases 6–9 |
| Dec 20 | Noureldin | Claude | Why does LightGBM lose to "last value"? | Changed the model to predict the change from the last hour. Rejected further tuning: we report that "last value" still wins on MAE | Partly (case 9) |

## Cases where the AI was wrong (found while building and testing, Dec 11)

1. **Wrong column type.** The first schema stored the root server address as `INET`, but the loader
   sent text, so loading failed. Fixed by storing it as `TEXT`.
2. **Too many SQL parameters.** Loading the big table with `pandas.to_sql` in chunks of 10,000 rows
   went over PostgreSQL's limit of 65,535 parameters per statement. Replaced with `COPY`, which is
   also much faster.
3. **Anomaly rule flagged far too many hours.** The first z-score rule flagged any hour with a high
   loss z-score. Normal loss is almost always 0%, so its standard deviation is tiny and losing one or
   two pings out of ~45 in an hour already gave a huge z-score. Fixed by putting a floor on the
   standard deviation and also requiring loss of at least 10%.
4. **Wrong column names in the dashboard.** The map query used `latitude`/`longitude`, but the
   table has `lat`/`lon`. Caught when testing the app.
5. **Library outside the allowed list.** `DataFrame.to_markdown` needs the `tabulate` package, which
   is not in our allowed list. Replaced with a small helper in `src/utils.py`.

## Cases found on Dec 20 (reviewing the code and running it on real data)

6. **Outages were thrown away.** The anomaly script dropped every hour with no RTT, which are exactly
   the hours where all packets were lost, the most important kind of unusual hour. We fixed it,
   then removed the whole bonus anomaly task to keep the project simpler.
7. **Wrong time zone.** The hour-of-day query and chart used Bishkek time (UTC+6) for all four
   countries. Kazakhstan (since March 2024), Uzbekistan and Tajikistan are UTC+5. Fixed with a
   time zone per country.
8. **Download crashed on one timeout.** The retry code only handled "429 too many requests"; one
   slow RIPE Atlas response crashed the collector after 76 of 84 files. Added retries for network errors.
9. **Model set up the wrong way.** LightGBM predicted the RTT level directly and lost to "last value"
   on both MAE and RMSE. Predicting the change from the last hour fixed RMSE (now 7% better), but it
   still loses on MAE. We kept that honest result instead of tuning until it wins.
10. **Misleading cluster labels.** Cluster descriptions called 0.2% loss "high loss" because they
   compared with the median of all ISPs. Replaced with fixed thresholds (e.g. loss < 1% = low).

[Teammate: add at least one case of your own from your part, with what you changed.]
