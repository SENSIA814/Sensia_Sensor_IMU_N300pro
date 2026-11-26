# 开发与复现

在 Linux 环境中创建虚拟环境并安装分析依赖：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r n300_imu/requirements-analysis.txt
OPENBLAS_NUM_THREADS=1 python -m pytest -q tests
```

测试不需要真实硬件；流测试通过 PTY 注入协议帧，并检查 S600 采集模块在禁用 site-packages 时仍可运行。

## 修改算法

说明坐标、四元数乘法方向、噪声单位和初始化是否变化。使用相同数据与初始状态进行对比，并报告倾角、相对航向、偏置、协方差与处理耗时。保留失败场景；没有真值的记录只报告分歧，不把曲线平滑度当作精度。

`tests/fixtures/eskf_v1_1.py` 是冻结的历史对比实现，不应随当前算法一起修改。AHRS vendor 文件的校验和可以用 `THIRD_PARTY.json` 核对；需要升级时应单独说明来源、版本和兼容性结果。

## 修改采集链路

保持原始记录与显示抽样分离，明确设备时间戳和主机接收时间的用途。测试坏帧、缺样、时钟跳变、连接关闭和队列异常。正常采集不得隐式发送传感器配置命令。

## 提供问题信息

说明 Python/系统版本、连接方式、设备当前波特率、输出报文、异常现象和可复现步骤。可以提供经过审查的最小记录；不要提交 SSH 凭据、私钥、完整个人路径或无关日志。

`diagnostics/`、`recordings/`、原始 JSONL/CSV 和逐样本数组默认被忽略。结果图与匿名指标可以放入文档，但需说明设备、窗口、是否有真值，以及统计方法。

## 文档与图形

README 保持最短可用路径，详细操作放到 `docs/how-to/`，参数放到 `docs/reference/`，算法原理放到 `docs/explanation/`。技术 SVG 保持可编辑，截图注明实机、回放或仿真来源。
