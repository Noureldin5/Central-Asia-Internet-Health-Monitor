# Clustering results

56 ISPs (ASNs). KMeans best k = 6. DBSCAN eps = 0.91, min_samples = 3.

| method | clusters | silhouette | davies_bouldin | noise_points |
|---|---|---|---|---|
| country_baseline | 4 | -0.082 | 4.480 | 0 |
| kmeans | 6 | 0.439 | 0.627 | 0 |
| dbscan | 5 | 0.492 | 0.546 | 11 |

## KMeans clusters in plain words

- Cluster 0: fast (<30 ms), unstable (jitter >5 ms), some loss (1-5%) (median 17.4 ms, jitter 9.9 ms, loss 1.4%, IXPs 1, n=2)
- Cluster 1: very fast (<5 ms: a root server copy is inside the country), stable (jitter <2 ms), low loss (<1%) (median 1.4 ms, jitter 1.0 ms, loss 0.1%, IXPs 1, n=9)
- Cluster 2: fast (<30 ms), stable (jitter <2 ms), low loss (<1%) (median 13.5 ms, jitter 1.8 ms, loss 0.2%, IXPs 0, n=12)
- Cluster 3: fast (<30 ms), stable (jitter <2 ms), low loss (<1%) (median 18.9 ms, jitter 1.5 ms, loss 0.4%, IXPs 14, n=2)
- Cluster 4: fast (<30 ms), stable (jitter <2 ms), low loss (<1%) (median 20.6 ms, jitter 1.1 ms, loss 0.2%, IXPs 1, n=30)
- Cluster 5: very fast (<5 ms: a root server copy is inside the country), stable (jitter <2 ms), high loss (>5%) (median 0.5 ms, jitter 0.4 ms, loss 15.2%, IXPs 2, n=1)
