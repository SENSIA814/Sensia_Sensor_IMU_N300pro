# 命令行与工程参考

各模块的 `--help` 是参数的直接来源。默认参数可通过 `N300_HOST`、`N300_USER`、`N300_DEVICE` 配置；默认波特率为 921600。

## 入口

| 入口 | 作用 | 常用参数 |
| --- | --- | --- |
| `python -m n300_imu.app` | 桌面监视器 | `--host`、`--user`、`--device`、`--baud`、`--local`、`--connect`、`--compare`、`--replay` |
| `./启动IMU可视化.sh` | 自动连接的桌面入口 | 参数原样传给 `n300_imu.app`；`PYTHON` 指定解释器 |
| `python -m n300_imu.capture` | 无界面解算与录制 | 连接参数、`--duration`、`--output` |
| `python -m n300_imu.raw_stream` | 标准库原始采集 | `--device`、`--baud`、`--duration`、`--stdio-control` |
| `python -m n300_imu.configure` | 显式配置设备 | `--device`、`--initial-baud`、`--output` |
| `python -m n300_imu.analyze` | 审核和绘制实机记录 | 记录目录；更多参数见 `--help` |
| `python -m n300_imu.verify_yaw_fix` | 原始字节的新旧 ESKF 回放 | 记录目录、`--output`、可重复 `--window name:start:end` |
| `python -m tools.n300_return_test` | 相对置零与回位测试 | 连接参数、必填 `--output` |
| `python -m tools.analyze_n300_return_test` | 全速回位分析 | 测试目录 |
| `python -m n300_imu.benchmark` | 三算法已知真值仿真 | 运行后写入 `diagnostics/` |
| `python -m tools.benchmark_n300_yaw_fix` | 新旧 ESKF 已知真值仿真 | 运行后写入 `diagnostics/` |

`tools.verify_n300_gui` 是需要真实硬件和桌面的连接、停止、重连检查，会启动和停止采集，不属于离线单元测试。

## 环境变量

| 变量 | 默认 / 含义 |
| --- | --- |
| `N300_HOST` | `s600`，SSH 主机名或地址 |
| `N300_USER` | `sunrise`，SSH 用户 |
| `N300_DEVICE` | `/dev/ttyACM0`，串口设备 |
| `N300_SSH_CONTROL_PATH` | 默认未设置；可指定已登录且与目标匹配的 SSH 控制 socket |
| `PYTHON` | 启动脚本使用的解释器，默认 `python3` |
| `OPENBLAS_NUM_THREADS` | 建议设为 `1`，减少小矩阵滤波的线程开销；启动脚本会设置 |

程序不会自动读取 `.env` 文件；环境变量必须由 shell 或调用程序提供。不要把密码或私钥写入仓库。

## 文件职责

| 文件 | 职责 |
| --- | --- |
| `protocol.py` | 帧同步、CRC、字段解码和单位换算 |
| `stream.py` | Linux 串口封装、默认连接参数、旧单进程诊断入口 |
| `raw_stream.py` | 独立读取线程、有界队列、原始流和控制事件 |
| `timing.py` | 设备时间间隔、缺样与相对接收延迟 |
| `eskf.py` | 六维误差状态滤波器、静置初始化、设备时钟处理 |
| `comparison.py` | AHRS 包装、Suh-IKF 适配、共同初始化 |
| `transport.py` | SSH 部署、传输和 PC 处理选择 |
| `pipeline.py` | 逐样本处理与质量统计 |
| `relay.py` | 与 GUI 分离的 PC 解算和全速记录进程 |
| `recording.py` | 原始字节、JSONL、CSV 记录 |
| `app.py` | Qt 控件、曲线和三维姿态 |
| `tests/fixtures/eskf_v1_1.py` | 仅用于对比的冻结旧实现，不能替代当前滤波器 |

## Python 最小接口

解析器只使用标准库。输入可以是任意大小的分块；收到完整、通过 CRC 与值检查的 HI91 帧后返回 `Sample`：

```python
from n300_imu.protocol import Parser

parser = Parser()
samples = parser.feed(serial_bytes)
for sample in samples:
    print(sample.as_dict())
print(parser.stats)
```

设备时钟和静置启动由 `Estimator` 管理：

```python
from n300_imu.eskf import Estimator

estimator = Estimator()
for sample in samples:
    event = estimator.update(sample)
    if event is not None and event["ready"]:
        print(event["quat_wxyz"], event["rpy_deg"])
```

这一接口示例只展示调用关系；要完成初始化，需要持续送入至少 2 秒符合静置条件的真实样本。下游必须检查 `ready`、时间重置和数据新鲜度。
