> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 皮划艇结伴时段召回台

水上运动俱乐部调度员用它处理双人艇结伴预约，取得具备等级和时间交集的双人下水编组。从时间和出发点两路找人，再比较不限制教练分组与带教约束重排后的编组。

## 启动与演示

```bash
docker compose up -d --build --wait
docker compose exec -T app python -m kayak_pair.cli pair-launch --summary
docker compose exec -T app python -m kayak_pair.cli pair-launch --case exception --summary
docker compose exec -T app python -m kayak_pair.cli pair-launch --case transfer --summary
docker compose exec -T app python -m kayak_pair.cli inspect launch_clock
docker compose exec -T app pytest -q
```

- 接口文档 `http://127.0.0.1:18291/docs`
- 工作台 `http://127.0.0.1:18291/`

调用 `/api/scenarios/regular` 或 `/api/scenarios/exception` 取业务单据，将其中的 `values` 原样 POST 到 `/api/run`。单独执行阶段时，可在接口文档里查看阶段契约。

CLI 的 `--input` 支持 JSON 文件与标准输入 `-`。`--stop-at` 可以在任一阶段停算。可将完整输出保存到文件，再执行 `verify <决策单路径> --input <原单据路径>` 核对。

运行 `compare <原单据路径> <修订单据路径>` 可以得到变更阶段和业务交接动作。HTTP 可将两份单据作为 `original` 和 `amendment` 提交给 `/api/compare`。

[业务规格](docs/SPEC.md)
