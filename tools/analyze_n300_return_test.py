"""Analyze the full 500 Hz record from tools.n300_return_test."""

import argparse
from datetime import datetime
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from n300_imu.eskf import rpy_degrees
from tools.n300_return_test import mean_quaternion, relative_quaternion, angle_degrees


def rotations(q):
    return Rotation.from_quat(np.asarray(q)[:, [1, 2, 3, 0]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('test_directory')
    root = Path(parser.parse_args().test_directory)
    state = json.loads((root/'state.json').read_text())
    if state['phase'] != 'complete':
        raise RuntimeError('The return stationary window is not complete')
    (root/'completed_test.json').write_text(json.dumps(state, ensure_ascii=False, indent=2)+'\n')
    rows = []
    markers = []
    with (Path(state['recording'])/'samples.jsonl').open() as source:
        for line in source:
            if not line.endswith('\n'):
                break
            d = json.loads(line)
            if d['type'] == 'marker':
                markers.append(d)
            if d['type'] != 'sample' or not d['ready']:
                continue
            if d['elapsed_s'] > state['final_end_s'] + 1e-8:
                if d['elapsed_s'] > state['final_end_s'] + 1.:
                    break
                continue
            if d['elapsed_s'] >= state['baseline_start_s'] - 1e-8:
                rows.append(d)
    t = np.array([d['elapsed_s'] for d in rows])
    stamps = np.array([d['device_time_ms'] for d in rows], dtype=np.int64)
    q = np.array([d['quat_wxyz'] for d in rows])
    ref = np.array(state['reference_quat_wxyz'])
    relative = rotations([ref]).inv() * rotations(q)
    angles = relative.as_euler('ZXY', degrees=True)[:, [2, 1, 0]]
    assert np.max(np.abs(angles[0]-rpy_degrees(relative_quaternion(ref, q[0])))) < 1e-9
    initial = t <= state['baseline_end_s']+1e-8
    final = t >= state['final_start_s']-1e-8
    moving = (t >= state['motion_first_s']) & (t < state['return_requested_s'])
    a = np.array([d['acc_m_s2'] for d in rows])
    gyro = np.array([d['gyro_deg_s'] for d in rows])
    bias = np.degrees([d['bias_rad_s'] for d in rows])
    qend = mean_quaternion(q[final])
    delta = relative_quaternion(ref, qend)
    unwrapped_final = np.degrees(np.unwrap(np.radians(angles[final]), axis=0))
    intervals, counts = np.unique((np.diff(stamps) & 0xffffffff), return_counts=True)
    comparisons = {}
    for name in ['eskf', 'ahrs', 'suh', 'device_reference']:
        values = [d['device_quat_wxyz'] if name == 'device_reference' else
                  d['algorithms'].get(name, {}).get('quat_wxyz') for d in rows]
        if any(value is None for value in values):
            comparisons[name] = {'valid': False}
            continue
        values = np.asarray(values)
        qstart = mean_quaternion(values[initial])
        qfinish = mean_quaternion(values[final])
        dq = relative_quaternion(qstart, qfinish)
        comparisons[name] = dict(relative_rpy_deg=rpy_degrees(dq),
                                 rotation_difference_deg=angle_degrees(dq),
                                 reference='own mean initial stationary orientation')
    result = dict(recording=state['recording'], reference_quat_wxyz=ref.tolist(),
                  external_orientation_ground_truth=False,
                  time_window_s=[float(t[0]), float(t[-1])], samples=len(t),
                  baseline_window_s=[float(t[initial][0]), float(t[initial][-1])], baseline_samples=int(initial.sum()),
                  final_window_s=[float(t[final][0]), float(t[final][-1])], final_samples=int(final.sum()),
                  intervals_ms={str(v):int(n) for v,n in zip(intervals,counts)},
                  rate_hz=float((len(t)-1)/(t[-1]-t[0])),
                  reset_epochs=sorted(set(d['time_resets'] for d in rows)),
                  missing_sample_count_increase=rows[-1]['missing_samples']-rows[0]['missing_samples'],
                  crc_errors_since_zero=state['stats']['crc_errors']-state['reference_stats']['crc_errors'],
                  startup_crc_errors=state['reference_stats']['crc_errors'],
                  startup_discarded_bytes=state['reference_stats']['discarded_bytes'],
                  startup_clock_resets=state['reference_time_resets'],
                  initial_mean_relative_rpy_deg=rpy_degrees(relative_quaternion(ref,mean_quaternion(q[initial]))),
                  final_mean_relative_rpy_deg=rpy_degrees(delta),
                  final_orientation_difference_deg=angle_degrees(delta),
                  final_rpy_std_deg=np.std(unwrapped_final,axis=0).tolist(),
                  final_rpy_change_deg=(unwrapped_final[-1]-unwrapped_final[0]).tolist(),
                  final_yaw_slope_deg_min=float(np.polyfit(t[final]-t[final][0],unwrapped_final[:,2],1)[0]*60),
                  gyro_abs_axis_peak_deg_s=np.max(np.abs(gyro),axis=0).tolist(),
                  gyro_norm_peak_deg_s=float(np.max(np.linalg.norm(gyro,axis=1))),
                  accel_norm_range_g=(np.array([np.min(np.linalg.norm(a,axis=1)),np.max(np.linalg.norm(a,axis=1))])/9.80665).tolist(),
                  gravity_accept_fraction_motion=float(np.mean([d['acc_update'] for d,take in zip(rows,moving) if take])),
                  max_gravity_axis_angle_update_rad=max(abs(d['acc_gravity_angle_component_rad']) for d in rows),
                  max_gravity_axis_bias_update_rad_s=max(abs(d['acc_gravity_bias_component_rad_s']) for d in rows),
                  initial_bias_deg_s=np.mean(bias[initial],axis=0).tolist(),
                  final_bias_deg_s=np.mean(bias[final],axis=0).tolist(),
                  algorithm_return_comparison=comparisons,markers=markers)
    (root/'analysis.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    np.savez_compressed(root/'trace_500hz.npz',t=t,relative_rpy_deg=angles,quat_wxyz=q,
                        gyro_deg_s=gyro,acc_m_s2=a,bias_deg_s=bias)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axs=plt.subplots(4,1,figsize=(12,10))
    colors=['#087fbc','#d68500','#9a54bd']
    names=['Roll / about initial Y','Pitch / about initial X','Yaw / about initial Z']
    step=10
    for axis in range(3):
        vals=angles[::step,axis].copy()
        jumps=np.r_[False,np.abs(np.diff(vals))>180]
        vals[jumps]=np.nan
        axs[axis].plot(t[::step],vals,color=colors[axis],lw=1.1)
        axs[axis].axvspan(state['baseline_start_s'],state['baseline_end_s'],color='green',alpha=.13)
        axs[axis].axvspan(state['final_start_s'],state['final_end_s'],color='green',alpha=.13)
        axs[axis].axvline(state['motion_first_s'],color='#888',ls='--',lw=.8)
        axs[axis].set_ylabel('deg');axs[axis].set_title(names[axis])
        axs[axis].set_xlim(t[0],t[-1]);axs[axis].grid(alpha=.2)
    for axis in range(3):
        end_values=unwrapped_final[:,axis]-np.mean(unwrapped_final[:,axis])
        axs[3].plot(t[final][::step]-t[final][0],end_values[::step],color=colors[axis],label=names[axis].split(' / ')[0])
    axs[3].set_title('Returned stationary window: variation around each axis mean')
    axs[3].set_ylabel('deg');axs[3].set_xlabel('Seconds after stationary window start')
    axs[3].legend(ncol=3);axs[3].grid(alpha=.2)
    axs[2].set_xlabel('Sensor elapsed time (s); green = initial/final stationary windows')
    fig.suptitle('500 Hz shake-and-return test | relative orientation | no external pose truth',y=.985)
    fig.subplots_adjust(left=.09,right=.98,bottom=.06,top=.93,hspace=.57)
    fig.savefig(root/'return_test.png',dpi=150);plt.close(fig)
    recorded_at=datetime.fromtimestamp(state.get('created_unix_s',state['updated_unix_s'])).astimezone().isoformat(timespec='seconds')
    values=result['final_mean_relative_rpy_deg']
    other='\n'.join(f"  {name}: {data.get('relative_rpy_deg')}" for name,data in comparisons.items())
    text=f'''N300 Pro 摇动回位测试结果（{recorded_at}）
已按起始姿态建立相对零点，原始数据与 ESKF 状态未重置。
定义：q_relative = inverse(q_initial) * q_current；Roll/Pitch/Yaw 为 312 顺序、相对初始传感器坐标系。
初始零点取界面 {state['reference_ui_samples']} 个有效快照的四元数平均；下面分析使用完整 500 Hz 数据。

放回后 {result['final_window_s'][1]-result['final_window_s'][0]:.3f} 秒、{result['final_samples']} 帧静置均值：
  ΔRoll = {values[0]:+.6f}°
  ΔPitch = {values[1]:+.6f}°
  ΔYaw = {values[2]:+.6f}°
  四元数总旋转差 = {result['final_orientation_difference_deg']:.6f}°
末段三轴标准差 = {result['final_rpy_std_deg']} °
末段三轴首尾变化 = {result['final_rpy_change_deg']} °
末段 Yaw 线性趋势 = {result['final_yaw_slope_deg_min']:+.6f} °/min（仅本段约 10 秒拟合）。

测试窗口：{result['time_window_s']} s；{len(t)} 帧，间隔统计 {result['intervals_ms']} ms。
零点后 CRC 新增 {result['crc_errors_since_zero']}，缺样新增 {result['missing_sample_count_increase']}，全窗口初始化代次 {result['reset_epochs']}。
启动前缀已有 CRC {result['startup_crc_errors']}、丢弃 {result['startup_discarded_bytes']} 字节、时钟重置 {result['startup_clock_resets']}，均发生在零点建立之前，保留在原始日志。
最大三轴角速度绝对值：{result['gyro_abs_axis_peak_deg_s']} °/s；模长最大 {result['gyro_norm_peak_deg_s']:.3f} °/s。
加速度模长范围：{result['accel_norm_range_g']} g。
运动窗口重力观测接受比例：{result['gravity_accept_fraction_motion']:.3%}。
沿预计重力轴的角度/偏置更新最大值：{result['max_gravity_axis_angle_update_rad']:.6e} rad / {result['max_gravity_axis_bias_update_rad_s']:.6e} rad/s。

各算法按各自初始静置均值归零后的回位三轴角度（°）：
{other}
device_reference 是设备内置解算，只作为另一输出参考；其融合、航向基准和误差与 Python 六轴估计不同，不能作为外部真值。

结论范围：本次倾角回位接近起点，Yaw 存在上述回位差。用户是大致放回，缺少机械定位/外部姿态参考，不能把全部回位差直接认定为算法误差，也不能认定全部是真实朝向变化。
没有进行位置估计；IMU 不能凭这组姿态数据判断空间位置是否准确复原。
记录目录：{state['recording']}
analysis.json 为全速指标；trace_500hz.npz 保存完整测试轨迹；return_test.png 绘图取 50 Hz 显示采样。
'''
    (root/'回位测试报告.txt').write_text(text,encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
