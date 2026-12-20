# Defence notes

Each of you must be able to answer all of these alone. Practise out loud.

## The project in 30 seconds
We measure internet health in four Central Asian countries using RIPE Atlas pings to root DNS
servers, link probes to ISPs (PeeringDB, iptoasn), store it in PostgreSQL, forecast next-hour
latency, cluster ISPs by quality, flag unusual hours, and show it in Streamlit.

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
That's a limitation and a reason some anomalies are routing changes, not outages.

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

**How do you evaluate anomaly detection without labels?** We can't compute accuracy on real data.
We compare the two methods' overlap and inspect top hours by hand. On practice data with injected
spikes we checked that both methods find them (recall), which tests the code, not the real world.

**Isolation Forest in one sentence?** Builds random trees that split the data; unusual points are
isolated in few splits, so a short average path = anomaly.

**What would you do with more time?** More probes and months, IPv6, traceroute data to see where
latency is added, compare with other targets that are not anycast.

## Who wrote what
Be ready to walk through any file. Run the pipeline yourself on practice data at least once
(`make practice`) and on real data before the defence.
