# 从接线到第一段记录

目标：在 Linux PC 上看到 N300 Pro 的原始数据和姿态，并保存一段可回放记录。以下使用 S600 读取 USB 串口、PC 解算的方式。

## 1. 准备环境

- N300 Pro 通过实际使用的 USB/串口转换器连接 S600，供电和电气接口按设备手册确认。
- PC 与 S600 能够互通；两端安装 Python 3。PC 需要图形桌面，S600 不需要 NumPy 或 GUI。
- 设备已经输出 HI91，波特率 921600、周期 2 ms。如果尚未配置，先完成[设备配置](../how-to/operations.md#设置设备为-500-hz)。

在 S600 上查找串口：

```bash
ls -l /dev/serial/by-id/
```

优先使用稳定的 `by-id` 路径。`/dev/ttyACM0` 是文档示例，并非所有设备都会枚举为这个名称。当前用户必须具有串口读写权限。

## 2. 建立 SSH 登录

以下 `192.168.1.100` 是示例地址：

```bash
ssh sunrise@192.168.1.100
```

确认目标设备和主机指纹，登录后执行 `python3 --version`，再退出回到 PC。采集程序使用 `BatchMode=yes` 与已知主机校验，不会在 GUI 内询问密码。

可以配置 SSH 密钥；也可以在 PC 终端建立一个已登录的复用会话：

```bash
ssh -M -S /tmp/n300_s600_control -o ControlPersist=3600 \
  -fN sunrise@192.168.1.100
export N300_SSH_CONTROL_PATH=/tmp/n300_s600_control
```

复用会话的主机和用户必须与程序的 `--host`、`--user` 一致。密码只在 SSH 终端中输入，不写入代码或配置文件。

## 3. 安装 PC 依赖

```bash
git clone https://github.com/SENSIA814/Sensia_Sensor_IMU_N300pro.git
cd Sensia_Sensor_IMU_N300pro
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r n300_imu/requirements.txt
```

如果系统缺少 `venv`，先通过发行版的软件包管理器安装对应的 Python venv 包。GUI 依赖 NumPy 与 PyQt5；分析和测试另需 SciPy、Matplotlib、pytest。

## 4. 开始采集

```bash
python -m n300_imu.app --host 192.168.1.100 --user sunrise \
  --device /dev/ttyACM0 --connect
```

程序会将标准库采集代码打包到 S600 用户目录的 `.cache/n300_imu/` 并启动；滤波器运行在 PC。日常连接不会发送设备配置命令。

将 IMU 放稳，至少静置 2 秒。成功时可以看到：

1. 状态变为 ESKF v1.2 已运行。
2. 采样率接近 500 Hz，帧计数持续增长。
3. 三维姿态和曲线更新，左下角出现记录目录。

原始加速度模长在静置时约为 1 g，不能期待三轴都为零。初始 Roll/Pitch 反映实际倾斜，只有相对 Yaw 从零开始。

## 5. 保存并回放

保持静置约 30 秒，点击“断开并保存”。程序释放串口，记录末尾保存结束摘要。将实际记录目录替换到下面命令：

```bash
python -m n300_imu.app --replay diagnostics/n300_imu/runs/run_example/samples.jsonl
```

回放界面会显示历史数据标识。目录中的 `serial.bin` 保留收到的原始字节，`samples.jsonl` 和 `samples.csv` 保留逐样本输出。

你现在已有第一段可复核记录。接下来可以进行[相对零点与摇动回位测试](../how-to/operations.md#相对零点与摇动回位)，或阅读[数据字段说明](../reference/protocol.md)。
