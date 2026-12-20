# Defence notes

Each of you must be able to answer all of these alone. Practise out loud.

## The project in 30 seconds
We measure internet health in four Central Asian countries using RIPE Atlas pings to root DNS
servers, link probes to ISPs (PeeringDB, iptoasn), store it in PostgreSQL, forecast next-hour
latency, cluster ISPs by quality, and show it in Streamlit.

## Main results (say these numbers from memory)

- 176 probes downloaded, 157 kept; 56 ISPs; 4.9 million pings -> 314,434 hourly rows; 28 days.
- KG 10.6 ms and KZ 19.7 ms median latency vs UZ 66.4 ms and TJ 67.7 ms. Loss under 1% on average.
- Worst ISP by loss: KazNIC Semey (KZ, 15%). Evening (21:00) is ~7% slower than early morning.
- Forecast: "last value" MAE 0.58 ms beats LightGBM 0.74 ms; LightGBM has 7% lower RMSE (4.59 vs 4.95):
  fewer big misses. "Same hour yesterday" is bad (MAE 3.13) because there is almost no daily cycle.
- Clustering: country baseline silhouette -0.08, KMeans 0.44 (6 clusters), DBSCAN 0.49 (11 noise ISPs).
  The ISP matters more than the country.

**Why does the model lose on MAE, and why is that OK?** Most hours are the same as the previous
hour, so copying it is almost perfect. The model's value is around sudden jumps (routing changes),
which RMSE rewards. We report it honestly instead of tuning until it wins.

**Why predict the change instead of the RTT?** RTT goes from 0.2 to 200+ ms. A tree predicts an
average of training values in a leaf, so predicting the level is coarse. Predicting "how much will
it change from now" keeps all predictions near the current value.

## Likely questions

**Why these three sources?** Two JSON APIs and a TSV file: different formats, all free and public.
RIPE Atlas gives measurements; PeeringDB and iptoasn give who the ISP is and where it connects.

**Why PostgreSQL and not just CSV?** The data is relational (probe → ISP → IXPs, many-to-many), we
need time-range queries and joins, and the primary key stops duplicate measurements.

**What is RTT, jitter, packet loss?** RTT: time for a ping to go and come back. Jitter: how much
RTT varies (we use the standard deviation within the hour). Loss: % of pings with no answer.

**Why median and not mean RTT per hour?** One slow packet would pull the mean up; the median
describes the typical packet. p95 keeps the information about slow packets.

**What is anycast and why does it matter?** One IP address served by many servers worldwide; the
network sends you to the "closest" one. If routing changes, latency jumps even if the ISP is fine.
That's a limitation: a jump in latency can be a routing change, not a worse ISP.

**Why is a missing IXP count NULL and not 0?** An ISP not in PeeringDB might be at several IXPs; we
just don't know. Treating it as 0 would make it look worse. In clustering we fill it with 0 but
add an "in PeeringDB" flag so the model knows the difference.

**What is data leakage? Give an example from your project.** Using information at training time
that you would not have at prediction time. Example: a rolling mean that includes the current hour
contains the answer. We shift by one hour before rolling. Also: a random train/test split on time
series lets the model see the future; we split by time.

**Why two test sets?** Last week checks forecasting the future. Unseen probes check that the model
generalises to new probes, not just memorises each probe's level.

**Why baselines?** Without them, MAE = 1 ms means nothing. "Same hour yesterday" is a strong rule
because of daily patterns. If LightGBM barely beats it, we say so.

**MAE vs RMSE?** MAE is the average size of the error. RMSE squares errors first, so it punishes
big misses more. A model can tie on MAE but win on RMSE if it avoids big misses.

**Why LightGBM?** Fast gradient-boosted trees, handles non-linear effects and missing values,
works well on tabular features like lags.

**KMeans vs DBSCAN?** KMeans needs k and makes round clusters, every point gets a cluster.
DBSCAN finds dense groups, doesn't need k, and marks outliers as noise (-1). We pick k by
silhouette and eps from the k-nearest-neighbour distances.

**Silhouette and Davies–Bouldin?** Silhouette: how close a point is to its own cluster vs the next
one (−1 to 1, higher is better). Davies–Bouldin: average similarity between each cluster and its
most similar one (lower is better).

**Why scale features before clustering?** Otherwise RTT in ms (tens to hundreds) would dominate
loss % and IXP count.

**Why log RTT?** RTT is skewed: a few very slow ISPs would stretch the scale.

**What would you do with more time?** More probes and months, IPv6, traceroute data to see where
latency is added, compare with other targets that are not anycast.

## Who wrote what
Be ready to walk through any file. Run the whole pipeline yourself at least once before the defence.
