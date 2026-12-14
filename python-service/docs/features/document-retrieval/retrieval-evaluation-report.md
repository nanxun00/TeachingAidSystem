# Retrieval 固定评测报告

> 日期：2026-12-11 ｜ 数据：合成 ｜ Embedding：Fake ｜ 状态：实现回归基线

## 数据集

- 数据集版本：`2026-12-08.1`
- 课程问题：50 条。
- 每条标注一个相关 Chunk、资源版本和页码。
- Top-K：10。
- 数据仅用于实现回归，不代表真实课程语料或生产 SLA。

## 对照方案

| 方案 | 配置 |
| --- | --- |
| BM25 | 仅 BM25 通道 |
| Hybrid | BM25 + Dense + RRF；Fake Embedding 128 维 |
| Hybrid+Rerank | Hybrid 后启用测试用词元重叠 Reranker；测试成本单价 0.5/百万输入字符 |

## 结果

| 方案 | Recall@10 | MRR@10 | 来源正确率 | p50 | p95 | 失败数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BM25 | 1.0000 | 0.9407 | 1.0000 | 0.4960 ms | 0.6582 ms | 0 |
| Hybrid | 1.0000 | 0.9392 | 1.0000 | 1.1908 ms | 1.3378 ms | 0 |
| Hybrid+Rerank | 1.0000 | 0.9083 | 1.0000 | 1.3692 ms | 1.5722 ms | 0 |

## Rerank 调用成本

| 方案 | 调用次数 | 候选数 | 输入字符 | 估算成本 |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 0 | 0 | 0 | 0 |
| Hybrid | 0 | 0 | 0 | 0 |
| Hybrid+Rerank | 50 | 1876 | 40032 | 0.020016 |

正式 Provider 接入后必须替换测试单价，报告实际模型、Token 或字符计费和账单口径。

## 结论

当前合成数据上 BM25、Hybrid 和 Hybrid+Rerank 的 Recall 与来源正确率相同，
但测试 Reranker 降低了 MRR，并增加延迟。因此当前结果不支持“启用 Rerank
一定提升质量”的结论。

后续必须使用真实脱敏课程语料和正式 Embedding/Reranker 重跑同一评测集，
再决定各业务场景是否默认启用 Rerank。

## 失败案例

评测报告通过 `RetrievalEvaluationReport.to_dict()` 输出失败问题、相关 Chunk、
实际返回 Chunk、Recall、MRR 和来源正确性。当前固定合成数据无失败案例；
测试通过移除一个标注 Chunk，验证失败明细能准确保留问题和检索结果。

标注和版本管理规则见 [评测集与人工标注规范](retrieval-evaluation-annotation-guide.md)。
