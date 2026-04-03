# `.specify` — Spec Kit 元数据

本目录包含 **Spec Kit 宪章**（`memory/constitution.md`）。

若需安装官方 CLI 脚本模板（`scripts/`、`templates/`），可在仓库根执行：

```bash
uv tool install specify-cli --from git+https://github.com/github/spec-kit.git
specify init . --ai cursor --no-git   # 按需；勿覆盖已有 specs/
```

**本仓库已手写** `specs/001-alphaflow-platform/`，与官方 `specify init` 生成结构 **对齐**，便于在 Cursor 中使用 `/speckit.*` 系列命令时引用同一套文件。
