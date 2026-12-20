# Clustering results

Unit: asn (19 units). KMeans best k = 3. DBSCAN eps = 1.44, min_samples = 3.

| method | clusters | silhouette | davies_bouldin | noise_points |
|---|---|---|---|---|
| country_baseline | 4 | -0.084 | 3.085 | 0 |
| kmeans | 3 | 0.565 | 0.527 | 0 |
| dbscan | 2 | 0.577 | 0.559 | 4 |

## KMeans clusters in plain words

- Cluster 0: fast, stable, low loss (median 40 ms, jitter 1.2 ms, loss 0.3%, IXPs 0, n=3)
- Cluster 1: fast, stable, low loss (median 59 ms, jitter 1.8 ms, loss 0.5%, IXPs 2, n=7)
- Cluster 2: slow, unstable, high loss (median 105 ms, jitter 6.0 ms, loss 3.5%, IXPs 1, n=9)
