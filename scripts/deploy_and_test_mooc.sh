#!/usr/bin/env bash
# ============================================================
# MOOC 同步部署与验证脚本
# 用于在目标环境重启后端并执行一次同步验证
# ============================================================
set -e

BACKEND_DIR="/srv/ai-edu/backend"
PYTHON="/root/miniconda3/bin/python3"
PY_SCRIPT="/tmp/fix_admin_and_bind_mooc.py"

echo "=== [1/4] 准备上传网关改动 ==="
echo "  -> 请先由调用方通过 scp 或 rsync 上传目标文件"

echo ""
echo "=== [2/4] 重启后端服务 ==="
pkill -f uvicorn || true
sleep 2

cd "$BACKEND_DIR"
nohup "$PYTHON" -m uvicorn app:app \
    --host 0.0.0.0 \
    --port 8000 \
    --workers 2 \
    --log-level info \
    > /tmp/uvicorn.log 2>&1 &
BACKEND_PID=$!
echo "  -> 后端进程号: $BACKEND_PID"
sleep 5

if ! curl -sf http://127.0.0.1:8000/api/v1/health > /dev/null 2>&1; then
    echo "  [WARN] 健康检查失败，输出最近日志："
    tail -20 /tmp/uvicorn.log
fi

echo ""
echo "=== [3/4] 执行 MOOC 绑定与同步脚本 ==="
"$PYTHON" "$PY_SCRIPT"

echo ""
echo "=== [4/4] 完成 ==="
echo "  可使用以下命令检查 mastery_records 数量："
echo "  psql -U <db_user> -d <db_name> -c 'SELECT COUNT(*) FROM mastery_records;'"
