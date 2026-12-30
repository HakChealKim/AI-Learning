# Week 4 Performance Comparison

- Dataset: `2026-12-30.crm-retrieval.v1`
- Ran at: `2026-12-30T01:48:43.317605+00:00`
- Embedding: `hashing-standin-v1` stand-in=`True`

| Variant | Label | Recall@K | Coverage | Precision@K | Selection | Latency ms | Candidates |
|---------|-------|----------|----------|-------------|-----------|------------|------------|
| A | Original Query + Embedding | 0.7117 | 0.7117 | 0.3100 | 0.5400 | 0.7026 | 4.1400 |
| B | Query Rewrite + Embedding | 0.8783 | 0.8783 | 0.3700 | 0.6700 | 0.6545 | 4.2500 |
| C | Query Rewrite + BM25 + Embedding + RRF | 0.9417 | 0.9417 | 0.4120 | 0.8000 | 1.0319 | 4.5800 |
| D | Hybrid Retrieval + Mandatory Injection + Reranker | 0.9950 | 1.0000 | 0.4940 | 0.9700 | 1.3371 | 8.1800 |

