# 规格与契约索引

**全仓导航**（monorepo 目录、命令矩阵、001/002 分层）：[**docs/PROJECT-GUIDE.md**](../PROJECT-GUIDE.md) · **代码入口与大文件**：[**docs/CODEMAP.md**](../CODEMAP.md)。

权威 **Spec Kit** 特性包位于仓库 **[`.specify/specs/`](../../.specify/specs/README.md)**（如 `001-alphaflow-platform`：spec / plan / tasks / contracts）。

根目录 **[`contracts/`](../../contracts/)** 存放与实现对齐的副本（说明见 **[`contracts/README.md`](../../contracts/README.md)**，例如 `schemas/openapi-ts.yaml`、双份镜像与 Webhook）；变更 API 时请与 `.specify/specs/001-alphaflow-platform/contracts/` **同步** 或明确单一真源。
