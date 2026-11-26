# N300 IMU Python 包

工程介绍与启动入口见 [仓库 README](../README.md)。

- [第一段记录](../docs/tutorials/first-recording.md)
- [配置、采集、回放与回位测试](../docs/how-to/operations.md)
- [协议与数据定义](../docs/reference/protocol.md)
- [ESKF 与工程边界](../docs/explanation/estimation.md)
- [验证结果](../docs/validation/results.md)

S600 默认执行标准库 `raw_stream`，PC 执行滤波与日志，Qt 窗口只处理显示快照。直接在仓库根目录通过 `python -m n300_imu.app` 使用。
