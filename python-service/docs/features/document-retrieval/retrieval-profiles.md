# Retrieval Top-K 配置档案

> 更新：2026-12-13 ｜ 状态：结构已实现，生产默认值待负责人确认

## 目的

不同业务场景需要不同 Top-K、候选召回和 Rerank 配置。`RetrievalProfileRegistry` 提供稳定的场景名称解析，但不在代码中写死任何业务默认值。

## 使用方式

调用方显式注入场景配置：

```python
registry = RetrievalProfileRegistry(
    {
        "course-qa": RetrievalConfig(default_top_k=6),
        "question-generation": RetrievalConfig(default_top_k=10),
    }
)
config = registry.resolve("course-qa")
```

然后将配置注入 `RetrievalApplicationService`。请求级 `top_k` 仍通过 `RetrievalConfig.resolve_top_k` 校验。

## 边界

- 不提供未确认的生产默认值和上下限。
- 场景名称由装配层提供。
- 未知场景返回 `ValidationError`。
- 空名称、空注册表和错误配置类型被拒绝。
- 配置对象为冻结数据类，解析后不会共享可变状态。

正式场景名称、Top-K 范围和 Rerank 策略需要负责人确认后才能写入环境或部署配置。
