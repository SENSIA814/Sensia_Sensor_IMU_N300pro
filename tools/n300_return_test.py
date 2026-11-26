"""Interactive shake-and-return test; relative display only, full-rate logs unchanged."""

import argparse
from collections import deque
import json
from pathlib import Path
import signal
import sys
import time

import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets

from n300_imu.app import Window
from n300_imu.eskf import multiply, rpy_degrees
from n300_imu.stream import DEFAULT_DEVICE, DEFAULT_BAUD, DEFAULT_HOST, DEFAULT_USER


def mean_quaternion(quaternions):
    q = np.asarray(quaternions, dtype=float)
    q = q / np.linalg.norm(q, axis=1)[:, None]
    _, v = np.linalg.eigh(q.T @ q)
    result = v[:, -1]
    return result if result[0] >= 0 else -result


def relative_quaternion(reference, current):
    inverse = np.asarray(reference, dtype=float).copy()
    inverse[1:] *= -1
    q = multiply(inverse, current)
    return q / np.linalg.norm(q)


def angle_degrees(q):
    q = np.asarray(q) / np.linalg.norm(q)
    return float(np.degrees(2 * np.arctan2(np.linalg.norm(q[1:]), abs(q[0]))))


class ReturnWindow(Window):
    def __init__(self, args, output):
        self.output = output
        self.output.mkdir(parents=True, exist_ok=True)
        self.reference = None
        self.raw_latest = None
        self.phase = 'initial_static'
        self.quiet = deque()
        self.meta = {'phase': self.phase, 'created_unix_s': time.time(), 'reference_kind': 'q_initial_inverse_times_q_current'}
        self.motion_detected = False
        self.last_save = 0.
        self.last_command = None
        super().__init__(args)
        self.setWindowTitle('N300 Pro · 500 Hz / 摇动回位测试')
        self.tabs.setTabText(0, '原始数据 / 相对起点姿态')
        self.tabs.setTabText(1, '三算法（各自启动坐标系）')
        self.plots[2].title = 'ESKF 相对起点姿态 · 三轴置零'
        self.experiment_button.setText('已放回，记录 10 秒静置')
        self.save_state()

    def mark(self, phase, message):
        if self.worker:
            self.worker.commands.put(dict(op='marker', phase=phase, message=message))

    def quiet_samples(self, event, seconds):
        good = (event['ready'] and event.get('rate_hz') == 500.
                and np.linalg.norm(event['gyro_deg_s']) < 2.
                and abs(np.linalg.norm(event['acc_m_s2']) - 9.80665) < .8)
        if not good:
            self.quiet.clear()
            return False
        if self.quiet and (event['time_resets'] != self.quiet[-1]['time_resets']
                           or event['elapsed_s'] - self.quiet[-1]['elapsed_s'] > .3):
            self.quiet.clear()
        self.quiet.append(event)
        while len(self.quiet) > 1 and event['elapsed_s'] - self.quiet[1]['elapsed_s'] >= seconds:
            self.quiet.popleft()
        if len(self.quiet) < 20 or event['elapsed_s'] - self.quiet[0]['elapsed_s'] < seconds:
            return False
        qs = [d['quat_wxyz'] for d in self.quiet]
        qmean = mean_quaternion(qs)
        return (max(angle_degrees(relative_quaternion(qmean, q)) for q in qs) < .3
                and max(np.std([d['acc_m_s2'] for d in self.quiet], axis=0)) < .15)

    def on_events(self, events):
        displayed = []
        for e in events:
            if e['type'] == 'sample':
                self.raw_latest = e
                if self.reference is not None and e['time_resets'] != self.meta['reference_time_resets']:
                    self.phase = 'invalid'
                    self.meta['invalid_reason'] = 'Device clock/reset changed after zero; do not compare across initialization.'
                if self.phase == 'initial_static' and self.quiet_samples(e, 3.):
                    self.reference = mean_quaternion([d['quat_wxyz'] for d in self.quiet])
                    self.phase = 'ready_to_move'
                    self.meta.update(reference_quat_wxyz=self.reference.tolist(),
                                     reference_time_resets=e['time_resets'],
                                     baseline_start_s=self.quiet[0]['elapsed_s'],
                                     baseline_end_s=e['elapsed_s'],
                                     reference_device_time_ms=e['device_time_ms'],
                                     reference_ui_samples=len(self.quiet),
                                     reference_stats=dict(self.stats),
                                     reference_missing_samples=e.get('missing_samples', 0))
                    self.mark('return_zero', 'Initial orientation reference saved; display is q0^-1 q, estimator unchanged.')
                    self.quiet.clear()
                    self.plots[2].values.clear()
                    self.save_state()
                    QtCore.QTimer.singleShot(200, lambda: self.grab().save(str(self.output/'zero_ui.png')))
                if self.reference is not None and e['ready']:
                    relative = relative_quaternion(self.reference, e['quat_wxyz'])
                    if not self.motion_detected and (angle_degrees(relative) > 3. or np.linalg.norm(e['gyro_deg_s']) > 8.):
                        self.motion_detected = True
                        self.meta['motion_first_s'] = e['elapsed_s']
                        self.mark('return_motion', 'Motion detected after saved orientation zero.')
                    if self.phase == 'final_static' and self.quiet_samples(e, 10.):
                        qend = mean_quaternion([d['quat_wxyz'] for d in self.quiet])
                        qreturn = relative_quaternion(self.reference, qend)
                        self.phase = 'complete'
                        self.meta.update(final_start_s=self.quiet[0]['elapsed_s'], final_end_s=e['elapsed_s'],
                                         final_ui_mean_relative_rpy_deg=rpy_degrees(qreturn),
                                         final_ui_rotation_difference_deg=angle_degrees(qreturn))
                        self.mark('return_complete', '10 seconds stationary return captured; full-rate analysis follows.')
                        self.save_state()
                        QtCore.QTimer.singleShot(200, lambda: self.grab().save(str(self.output/'returned_ui.png')))
                    e = dict(e, quat_wxyz=relative.tolist(), rpy_deg=rpy_degrees(relative))
            displayed.append(e)
        super().on_events(displayed)

    def start_experiment(self):
        if self.reference is None or self.phase not in ('ready_to_move', 'final_static'):
            return
        self.phase = 'final_static'
        self.quiet.clear()
        self.meta['return_requested_s'] = self.raw_latest['elapsed_s']
        self.mark('return_placed', 'User reports returned; wait for 10 continuous seconds stationary.')
        self.save_state()

    def update_experiment(self, fresh):
        pass

    def refresh(self):
        super().refresh()
        self.reset_button.setEnabled(False)
        fresh = bool(self.worker and self.worker.isRunning() and time.monotonic()-self.last_receive < .6 and not self.failure)
        self.experiment_button.setEnabled(fresh and self.phase == 'ready_to_move')
        labels = {'initial_static': '请在起始位置放稳静置，自动记录零点…',
                  'ready_to_move': '三轴相对零点已记录。可以摇动；放回后点击上方按钮。',
                  'final_static': '正在记录放回后的 10 秒静置，请松手保持不动。',
                  'complete': '回位测试完成，数据已标记。姿态显示仍相对于本次起点。',
                  'invalid': '测试中出现时间重置，本次回位比较已失效。'}
        self.experiment_label.setText(labels[self.phase])
        if self.reference is not None and self.latest and self.latest['ready']:
            a = self.latest['rpy_deg']
            self.angles.setText(f'ΔRoll {a[0]:+.2f}°  ΔPitch {a[1]:+.2f}°\nΔYaw {a[2]:+.2f}°（本次起点为零）')
        command_path = self.output/'control.json'
        if command_path.exists():
            try:
                command = json.loads(command_path.read_text())
                if command.get('id') != self.last_command:
                    self.last_command = command.get('id')
                    if command.get('op') == 'returned':
                        self.start_experiment()
            except (OSError, json.JSONDecodeError):
                pass
        if time.monotonic()-self.last_save > 1.:
            self.save_state()

    def save_state(self):
        self.last_save = time.monotonic()
        self.meta.update(phase=self.phase, recording=getattr(self, 'record_path', ''),
                         motion_detected=self.motion_detected, updated_unix_s=time.time(),
                         failure=getattr(self, 'failure', ''), stats=getattr(self, 'stats', {}))
        if self.raw_latest:
            self.meta['latest'] = {k:self.raw_latest.get(k) for k in
                                   ('elapsed_s','device_time_ms','rate_hz','time_resets','missing_samples',
                                    'rpy_deg','gyro_deg_s','acc_g','ready','eskf_revision')}
            if self.reference is not None and self.raw_latest['ready']:
                self.meta['latest_relative_rpy_deg'] = rpy_degrees(relative_quaternion(self.reference, self.raw_latest['quat_wxyz']))
        tmp = self.output/'state.tmp'
        tmp.write_text(json.dumps(self.meta, ensure_ascii=False, indent=2)+'\n')
        tmp.replace(self.output/'state.json')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', required=True)
    cli.add_argument('--host', default=DEFAULT_HOST)
    cli.add_argument('--user', default=DEFAULT_USER)
    cli.add_argument('--device', default=DEFAULT_DEVICE)
    cli.add_argument('--baud', type=int, default=DEFAULT_BAUD)
    cli.add_argument('--local', action='store_true')
    options = cli.parse_args()
    output = Path(options.output)
    if (output/'state.json').exists():
        cli.error('This directory already contains a test; choose a new output directory.')
    args = argparse.Namespace(host=options.host, user=options.user, device=options.device,
                              baud=options.baud, local=options.local, connect=True, replay=None, screenshot=None)
    app = QtWidgets.QApplication(sys.argv[:1])
    font = QtGui.QFont('Noto Sans CJK SC');font.setPixelSize(13);app.setFont(font)
    window = ReturnWindow(args, output)
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: window.close())
    window.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
