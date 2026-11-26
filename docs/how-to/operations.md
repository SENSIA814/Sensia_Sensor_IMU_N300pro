# 操作指南

以下命令均在仓库根目录执行，并使用已安装依赖的 Python 环境。

## 设置设备为 500 Hz

此流程会改变设备波特率和 HI91 输出周期，并请求保存。先停止占用串口的采集程序，再在**实际连接串口的 Linux 主机**上运行；这可以是 S600，也可以是 PC。

```bash
python3 -m n300_imu.configure --device /dev/ttyACM0 \
  --initial-baud 115200 --output n300_500hz_config.json
```

`--initial-baud` 必须填写设备当前波特率；已经是 921600 时就使用 921600。不要把未知配置当作 115200。

配置器读取版本、通信和用户配置，确认 HI91 后执行：

```text
SERIALCONFIG 921600          # 仅在当前波特率不同时发送
LOG HI91 ONTIME 0.002
LOG COMCONFIG
SAVECONFIG                  # 5 秒流验证通过后才请求保存
```

`COMCONFIG` 的 `ONTIME=2` 单位是毫秒。正常验证要求至少 2400 个有效帧、相邻间隔全为 2 ms、无 CRC 错误，之后检查保存应答。JSON 审计文件保留交互结果。保存应答不等于经过断电重启验证。

本工程的实测配置为 921600 / 8N1 / HI91 500 Hz。82 字节完整帧按 8N1 传输约需 410 kbit/s。输出率不等于有效传感器带宽。

## 连接不同设备

命令行参数优先于环境变量，环境变量优先于默认值：

```bash
export N300_HOST=192.168.1.100
export N300_USER=sunrise
export N300_DEVICE=/dev/ttyACM0
./启动IMU可视化.sh
```

默认主机名为 `s600`、用户为 `sunrise`、串口为 `/dev/ttyACM0`。启动脚本优先使用当前 Python 环境，也可通过 `PYTHON` 指定解释器。

```bash
PYTHON=/path/to/venv/bin/python ./启动IMU可视化.sh --host 192.168.1.100
```

如果使用 SSH 复用，先建立会话，再设置 `N300_SSH_CONTROL_PATH`。该路径必须指向已登录的控制 socket，不会扫描其他项目的会话。SSH 密钥和主机别名也可以由用户的标准 SSH 配置提供。

## 无界面采集

```bash
OPENBLAS_NUM_THREADS=1 python -m n300_imu.capture \
  --host 192.168.1.100 --device /dev/ttyACM0 \
  --duration 180 --output diagnostics/capture
```

USB 直接连接当前 PC 时增加 `--local`。记录自动进入独立子目录；`result.json` 保存结束摘要。`--duration 0` 表示持续采集，可按 Ctrl+C 结束。

## 回放与审核记录

安装分析依赖：

```bash
python -m pip install -r n300_imu/requirements-analysis.txt
```

然后使用实际记录路径：

```bash
python -m n300_imu.app --replay diagnostics/capture/run_example/samples.jsonl
OPENBLAS_NUM_THREADS=1 python -m n300_imu.analyze diagnostics/capture/run_example
```

分析器重新解析原始字节，核对 JSONL/CSV 与设备时间戳，并生成统计和曲线。只有 CRC 为零不足以证明没有丢帧：损坏帧头可能表现为字节丢弃和时间缺口。

## 相对零点与摇动回位

```bash
python -m tools.n300_return_test --host 192.168.1.100 \
  --device /dev/ttyACM0 --output diagnostics/return-test-01
```

1. 将 IMU 放在起点，等待初始化和 3 秒静置窗口。
2. 窗口保存初始四元数平均值，三轴显示切换为相对起点角度。
3. 摇动后放回。若要评估回位误差，应使用可重复的定位位置和朝向。
4. 点击“已放回，记录 10 秒静置”，松手并保持静止。
5. 显示测试完成后执行分析命令。

```bash
python -m tools.analyze_n300_return_test diagnostics/return-test-01
```

输出包括 `analysis.json`、`trace_500hz.npz`、`return_test.png` 和中文报告。每次测试使用新目录，程序拒绝覆盖已有测试。

这里的“置零”是 `q₀⁻¹ q`，不会重置滤波器、陀螺偏置或原始记录。回位角度相对于起始传感器坐标系，和逐项相减 Euler 角不同。没有外部姿态真值时，只能报告回位差。

## 复现 ESKF 新旧对比

```bash
OPENBLAS_NUM_THREADS=1 python -m n300_imu.verify_yaw_fix \
  diagnostics/capture/run_example --output diagnostics/yaw-comparison
```

输入目录必须含 `serial.bin`。旧版源码及校验和在 `tests/fixtures/`，回放器先校验文件，再把相同样本送入旧版和当前实现。报告独立计算校正前后的实际四元数和偏置增量。

已知真值仿真无需硬件：

```bash
OPENBLAS_NUM_THREADS=1 python -m n300_imu.benchmark
OPENBLAS_NUM_THREADS=1 python -m tools.benchmark_n300_yaw_fix
```

前者比较三种算法，后者比较冻结旧版与当前 ESKF。均使用独立 SciPy 轨迹，6 个场景、3 个随机种子、500 Hz 输入。

## 排错

| 现象 | 检查与处理 |
| --- | --- |
| SSH 连接失败 | 先在终端确认地址、用户名、已知主机和密钥；若依赖密码登录，建立并指定复用会话 |
| 串口权限不足 | 检查设备属组和当前用户权限，按发行版配置串口访问权限 |
| 串口占用 | 关闭其他采集程序；本程序使用进程锁和排他打开，不应同时运行两个读取实例 |
| 无有效 HI91 | 检查供电、接线、串口、实际波特率、输出报文；不要直接尝试保存新配置 |
| 初始化一直等待 | 放稳至少 2 秒；慢速恒转无法完全由 IMU 排除，启动时必须实际静止 |
| 显示“数据已过期” | 查看 SSH、采样中断和积压；不能把历史姿态当作当前姿态 |
| 时间重置增加 | 检查时间戳跳变与采样中断；滤波器会重新静置初始化，跨重置的姿态不连续 |
| 静止加速度不为零 | 原始数据包含重力；选择去重力估计曲线，并检查单位和坐标定义 |
| Yaw 缓慢变化 | 六轴解算缺少绝对航向参考；检查静置偏置和动态条件，不能靠显示归零解决误差 |

图形问题可先尝试无界面采集，区分采集链路和桌面依赖。S600 端标准库读取、PC 解算、Qt 绘图是不同执行环节。
