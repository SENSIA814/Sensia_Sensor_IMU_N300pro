<p align="center">
  <img src="assets/readme/hero.svg" width="100%" alt="SENSIA N300 Pro：以 500 Hz 采集原始 IMU 数据，用 Python 解算并比较姿态">
</p>

# N300 Pro · Python IMU Toolkit

**连接 N300 Pro 与 S600，读取原始加速度和角速度，实时观察三种姿态滤波器的结果。**

S600 采集端只依赖 Python 标准库；PC 使用 NumPy 解算、PyQt5 显示。支持直接连接 Linux PC，运行时不依赖 ROS 或厂家动态库。

[快速开始](#快速开始) · [实测结果](docs/validation/results.md) · [操作指南](docs/how-to/operations.md) · [协议与数据](docs/reference/protocol.md) · [算法说明](docs/explanation/estimation.md)

<p align="center">
  <img src="assets/readme/dashboard.png" width="100%" alt="真实录制数据的桌面回放：三维姿态、三轴加速度、角速度、ESKF 姿态与去重力加速度；部署信息已匿名化">
</p>

*界面来自实机录制数据的回放。全速采集、解算和记录为 500 Hz；界面使用约 20 Hz 快照、10 Hz 绘图。*

## 能做什么

| 能力 | 实现 |
| --- | --- |
| 原始测量 | HI91 二进制协议、CRC 校验；保留 g / m/s²、°/s / rad/s |
| 姿态解算 | 独立实现的六维 ESKF v1.2；对比 AHRS EKF 与 Suh-IKF |
| 实时观察 | 三维姿态、原始曲线、三算法姿态与偏置曲线 |
| 完整记录 | 串口原始字节、500 Hz JSONL / CSV、动作阶段和质量指标 |
| 摇动回位 | 初始四元数设为相对零点，记录放回后的静置偏差 |
| 离线验证 | 原始字节回放、冻结旧版 ESKF 对比、已知真值仿真 |

### 实测，而非标称

一次约 3 分钟的 N300 Pro + S600 静置采集获得 **89,966 帧**，全部相邻设备时间间隔为 **2 ms**；有效流没有缺样、CRC 错误或时间重置。打开串口时丢弃了 94 个不完整前缀字节。

将同一份原始数据送入旧版与 v1.2，约 178 秒有效静置窗口的相对 Yaw 变化由 **约 +20.4° 降至 +0.11°**。这验证了重力校正引入的航向耦合修复，不是绝对航向精度指标。

<p align="center">
  <img src="assets/readme/yaw-comparison.png" width="100%" alt="同一静置记录的新旧 ESKF 对比：旧版 Yaw 持续增加，v1.2 接近零；Roll 和 Pitch 曲线基本重合">
</p>

六轴输入没有绝对航向参考。持续线加速度也可能被误认为倾斜；完整结果包含未改善的场景，见 [验证条件、结果与局限](docs/validation/results.md)。

## 快速开始

面向 **Linux PC + S600**。本机验证环境为 PC Python 3.10、S600 Python 3.12。GUI 需要桌面会话；无界面采集不需要 Qt 窗口。

```bash
git clone https://github.com/SENSIA814/Sensia_Sensor_IMU_N300pro.git
cd Sensia_Sensor_IMU_N300pro

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r n300_imu/requirements.txt
```

先确认设备已设置为 **921600 baud、HI91 每 2 ms 输出**，并完成 S600 的 SSH 登录与主机指纹确认。地址和串口需要替换为你的实际值：

```bash
python -m n300_imu.app \
  --host 192.168.1.100 --user sunrise \
  --device /dev/ttyACM0 --connect
```

启动后静置至少 **2 秒**。初始化完成后，界面显示采样率、姿态和记录目录。上述 IP 仅为示例；程序的默认主机名是 `s600`。

USB 直接插在 Linux PC 上时：

```bash
python -m n300_imu.app --local --device /dev/ttyACM0 --connect
```

首次接入请按 [从接线到第一段记录](docs/tutorials/first-recording.md) 完成检查。日常采集不会发送设备配置命令；需要更改波特率和输出周期时，使用单独的 [设备配置流程](docs/how-to/operations.md#设置设备为-500-hz)。

## 常用任务

```bash
# 30 秒无界面采集：S600 读取，PC 解算并保存
python -m n300_imu.capture --host 192.168.1.100 --duration 30

# 查看已有记录；界面明确标为回放
python -m n300_imu.app --replay recordings/example/samples.jsonl

# 初始姿态置零，摇动后放回，记录 10 秒静置
python -m tools.n300_return_test \
  --host 192.168.1.100 --output diagnostics/return-test-01
```

回位窗口只改变显示参考：`q_relative = inverse(q_initial) × q_current`。不会重新校准或修改滤波器状态。放回后点击“已放回，记录 10 秒静置”，再运行：

```bash
python -m pip install -r n300_imu/requirements-analysis.txt
python -m tools.analyze_n300_return_test diagnostics/return-test-01
```

更多入口见 [操作指南](docs/how-to/operations.md) 和 [命令行参考](docs/reference/cli.md)。

## 数据如何流动

```mermaid
flowchart LR
    IMU["N300 Pro · HI91 / 500 Hz"] --> S600["S600 · 标准库串口采集"]
    S600 -->|SSH / 原始样本| PC["PC 独立进程 · 三算法解算"]
    PC --> LOG["500 Hz · 原始字节 / JSONL / CSV"]
    PC -->|约 20 Hz 快照| UI["Qt 窗口 · 10 Hz 绘图"]
```

滤波积分使用设备毫秒时间戳。网络到达间隔只用于诊断；失联或积压时，界面会将姿态标为过期。[时间处理与工程边界](docs/explanation/estimation.md#时间与数据质量)

## 数据与算法边界

- 原始加速度是设备输出的比力，**包含重力**；去重力加速度是依赖姿态的估计值。
- 坐标保留厂家 RFU：X 右、Y 前、Z 上。Euler 顺序为 `Rz(Yaw) Rx(Pitch) Ry(Roll)`；Roll 绕 Y，Pitch 绕 X。
- Python 滤波器使用加速度与角速度。磁场和设备内置姿态仅作记录或参考。
- Yaw 是相对航向，长时间仍会漂移；本项目不提供位置定位，也没有完成底盘安装外参标定。
- 实机手动回位没有外部姿态真值，回位差不能直接当作算法精度。

## 文档地图

| 目的 | 文档 |
| --- | --- |
| 跑通第一段数据 | [入门教程](docs/tutorials/first-recording.md) |
| 配置、录制、回放、排错 | [操作指南](docs/how-to/operations.md) |
| 查参数和文件职责 | [命令行与工程参考](docs/reference/cli.md) |
| 查字节布局、单位和坐标 | [协议与数据参考](docs/reference/protocol.md) |
| 理解 ESKF、重力约束与时间处理 | [算法说明](docs/explanation/estimation.md) |
| 查看实机与仿真证据 | [验证结果](docs/validation/results.md) |

## 开发与许可

```bash
python -m pip install -r n300_imu/requirements-analysis.txt
OPENBLAS_NUM_THREADS=1 python -m pytest -q tests
```

当前发布包已通过 **29 项自动测试**。测试覆盖协议拆包与错误恢复、设备时钟、真实 PTY 数据流、四元数与协方差、重力航向约束，以及相对姿态零点。无需连接硬件即可运行。[贡献与复现](CONTRIBUTING.md)

第三方源码固定版本并保留原许可证。AHRS 使用上游源码，Suh-IKF 是有明确差异的 Python 适配。本工程原创部分暂未指定开源许可证；具体范围见 [第三方组件与许可说明](THIRD_PARTY_NOTICES.md)。
