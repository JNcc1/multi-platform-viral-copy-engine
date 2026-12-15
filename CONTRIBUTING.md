# 贡献指南

感谢你考虑为本项目贡献代码。以下约定可以帮助我们更快地合并你的改动。

## 开发环境

```bash
# 安装开发与测试依赖
pip install -r requirements-dev.txt
```

## 运行测试

```bash
pytest
```

所有外部 LLM / embedding 调用在测试中均已模拟，运行测试不会产生费用，也不会写入真实 `history.db`。

## 代码风格

- Python 遵循 [PEP 8](https://peps.python.org/pep-0008/)（缩进 4 空格，见 `.editorconfig`）
- 保持与现有代码一致的分段注释风格
- 新增功能请补充对应的单元测试

## 提交信息约定

使用祈使语气、简洁描述，推荐以下前缀：

| 前缀 | 用途 |
|---|---|
| `feat:` | 新功能 |
| `fix:` | 修复缺陷 |
| `docs:` | 文档改动 |
| `test:` | 测试相关 |
| `chore:` | 构建、依赖、杂项 |

## 提交流程

1. Fork 本仓库，并基于 `main` 创建特性分支
2. 完成改动后本地运行 `pytest` 确保通过
3. 提交 Pull Request，在描述中说明变更内容与验证结果

推送后 GitHub Actions 会自动运行同一套测试。
