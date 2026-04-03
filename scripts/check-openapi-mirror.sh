#!/usr/bin/env bash
# 校验两份 OpenAPI 是否一致（修改任一侧后须同步复制，见 README / SPEC-SYNC）。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
A="${ROOT}/contracts/schemas/openapi-ts.yaml"
B="${ROOT}/.specify/specs/001-alphaflow-platform/contracts/openapi-ts.yaml"
for f in "$A" "$B"; do
  if [[ ! -f "$f" ]]; then
    echo "check-openapi-mirror: 缺少文件 $f" >&2
    exit 1
  fi
done
if cmp -s "$A" "$B"; then
  echo "check-openapi-mirror: OK（openapi-ts.yaml 双份一致）"
  exit 0
fi
echo "check-openapi-mirror: 两份 openapi-ts.yaml 不一致。以 contracts/schemas 为工作副本时可执行：" >&2
echo "  cp contracts/schemas/openapi-ts.yaml .specify/specs/001-alphaflow-platform/contracts/openapi-ts.yaml" >&2
echo "--- diff（前 120 行）---" >&2
diff -u "$B" "$A" | head -n 120 >&2 || true
exit 1
