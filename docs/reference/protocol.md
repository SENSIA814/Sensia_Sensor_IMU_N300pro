# HI91 协议与数据定义

实现按商家提供的 HI13 指令与编程手册、N300 Pro 用户手册、CRC 说明与 Python 示例核对。仓库不包含商家的完整资料包、安装程序或固件。

## 帧结构

```text
5A A5 | payload_length:u16-le | crc:u16-le | payload
```

HI91 的 payload 为 76 字节，完整帧 82 字节。CRC-16/XMODEM 初值为 0，校验覆盖前 4 字节及 payload，跳过帧中的 CRC 字段。

| payload 偏移 | 内容 | 编码 / 单位 |
| --- | --- | --- |
| 0 | 标签 `0x91` | uint8 |
| 1 | PPS 同步字段 | uint16，保留原值 |
| 3 | 温度 | int8，°C |
| 4 | 气压 | float32，Pa |
| 8 | 设备时间 | uint32，ms |
| 12 | 三轴加速度 | 3 × float32，g |
| 24 | 三轴角速度 | 3 × float32，°/s |
| 36 | 三轴磁场 | 3 × float32，µT |
| 48 | 设备 Roll/Pitch/Yaw | 3 × float32，° |
| 60 | 设备四元数 | 4 × float32，WXYZ |

多字节字段为小端。PPS 字段不当作状态字或连续积分时钟。解析器支持拆包、粘包、CRC 失败和非法长度后的重新同步，并拒绝非有限数值。

## 单位与坐标

“原始”指设备报文中的出厂校准测量，不是 ADC 计数。加速度为比力，静止时模长约 1 g。单位转换使用标准重力 `g = 9.80665 m/s²`。

- `acc_g`、`gyro_deg_s`：报文原值，未减偏置、未平滑。
- `acc_m_s2`、`gyro_rad_s`：只进行单位转换。
- `bias_rad_s`：ESKF 估计的陀螺偏置，内部积分时扣除。
- `linear_acc_body_m_s2`：传感器系去重力估计 `f − Rᵀ[0,0,g]`。
- `linear_acc_world_m_s2`：局部世界系去重力估计 `R f − [0,0,g]`。

厂家默认 RFU：X 向右、Y 向前、Z 向上，右手旋转。程序保留设备输出轴定义，不自动识别历史轴映射设置，也不标定底盘安装外参。

四元数采用 Hamilton WXYZ，表示传感器到局部世界的旋转。Euler 显示采用 **312 / Z-X-Y**：

```text
R = Rz(Yaw) Rx(Pitch) Ry(Roll)
```

因此 Roll 绕 Y、Pitch 绕 X。Pitch 接近 ±90° 时 Euler 表示不唯一；四元数仍有效。局部世界 Z 向上，水平朝向由初始化定义，不是地理北向。

## 记录文件

| 文件 | 内容 |
| --- | --- |
| `serial.bin` | 收到的全部串口字节，包含错误和不完整帧 |
| `samples.jsonl` | 全速样本、帧十六进制、设备与主机时间、三算法状态，以及控制和质量事件 |
| `samples.csv` | 全速原始测量、姿态、偏置、去重力估计与阶段标记 |
| `result.json` | 无界面 capture 的结束摘要与最后样本 |

JSONL 常见事件为 `hello`、`sample`、`status`、`marker`、`recalibrate`、`summary`、`error`。初始化前姿态为无效值，CSV 对应列留空。全字段以 `Sample.as_dict()`、`Estimator.update()` 和 `recording.py` 为准。

`sample` 中的关键质量字段包括：

| 字段 | 含义 |
| --- | --- |
| `ready` | 本轮静置初始化是否完成 |
| `device_time_ms` / `dt_s` | 设备时间戳 / 实际积分间隔 |
| `time_resets` | 估计器遇到时间中断后重新初始化的次数 |
| `missing_samples` | 按预期 2 ms 间隔统计的缺样数量 |
| `acc_update` / `acc_nis` | 本次重力更新是否使用 / 创新检验值 |
| `eskf_revision` | 当前 ESKF 修订标识 |
| `acc_correction_rad` | 本次重力观测注入的局部姿态误差 |
| `acc_bias_correction_rad_s` | 本次重力观测注入的偏置修正 |
| `acc_gravity_angle_component_rad` | 姿态修正沿预计重力方向的分量 |
| `acc_gravity_bias_component_rad_s` | 偏置修正沿预计重力方向的分量 |
| `processing_us` | PC 单样本处理耗时 |

CRC、丢弃字节、帧数等统计出现在状态和结束事件中。相对接收延迟包含主机调度、USB 批量到达和时钟漂移，不是两端时钟同步后的绝对网络延迟。
