# 第三方组件与许可说明

本仓库原创代码暂未指定开源许可证。公开展示代码不表示已为原创部分选择 MIT、Apache 或其他许可；项目所有者可以后续明确授权条款。以下第三方组件继续受各自许可证约束。

## AHRS

- 来源：[Mayitzin/ahrs](https://github.com/Mayitzin/ahrs)
- 版本：0.4.0
- 固定提交：`d2764cdc498b2f76eced8c848ed1af87ee22f487`
- 包源码位置：[n300_imu/_vendor/ahrs](n300_imu/_vendor/ahrs)
- 许可证：[MIT 原文](n300_imu/_vendor/ahrs/LICENSE)
- 上游包源码未修改；本工程在 `comparison.py` 中适配坐标参考、初始化和噪声单位。

逐文件 SHA-256 保存在 [THIRD_PARTY.json](n300_imu/_vendor/THIRD_PARTY.json)。

## quaternion-kalman-filter / Suh-IKF

- 来源：[liviobisogni/quaternion-kalman-filter](https://github.com/liviobisogni/quaternion-kalman-filter)
- 固定提交：`75971946921e841e4a27679c3e3f6c58c392e049`
- 许可证：[MIT 原文](n300_imu/_vendor/quaternion-kalman-filter-LICENSE)
- 适配位置：`n300_imu/comparison.py`

保留 Suh 自适应外部加速度协方差的核心处理，并使用本工程的全角误差、指数传播、连续噪声积分和协方差重置。不包含磁场融合，不是原 MATLAB 工程的逐位复现。详见[算法差异](docs/explanation/estimation.md#三种算法的区别)。

## 运行依赖与资料

NumPy、PyQt5、SciPy、Matplotlib 和 pytest 通过依赖文件安装，保留其各自许可；本仓库不重新分发这些依赖的二进制安装包。

商家提供的 N300 Pro 资料用于协议核对，没有将完整商家资料包、安装器或固件重新发布。界面截图与结果图来自本工程的真实输出，已移除部署地址和本机路径。
