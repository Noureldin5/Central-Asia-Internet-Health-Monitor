# AI log

The course asks: which tool, what we asked, what changed or what we rejected, and at least 3 cases
where the AI was wrong. Add your own entries as you work; keep them honest and short.

| Date | Who | Tool | What we asked | What we used / changed / rejected | Was the AI wrong? |
|---|---|---|---|---|---|
| Dec 11 | Noureldin | Claude | Check the project plan against the real APIs | Changed: PeeringDB caching (rate limit), iptoasn dump instead of the old API, anycast caveat, unknown IXP count stored as NULL | No |
| Dec 11 | Noureldin | Claude | Build the first version of the whole project | Used as a starting point; we reviewed and re-ran every step | see below |
| | | | | | |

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

Add at least one case of your own from your work this week, with what you changed.
