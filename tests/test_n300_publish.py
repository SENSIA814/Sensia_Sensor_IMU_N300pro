"""Portable checkout and relative-orientation regression checks."""

import json
import os
import subprocess
import sys

import numpy as np
from scipy.spatial.transform import Rotation

from n300_imu.verify_yaw_fix import reference_module
from tools.n300_return_test import relative_quaternion, mean_quaternion, angle_degrees


def test_frozen_reference_is_available_without_private_recordings():
    assert hasattr(reference_module(), 'AttitudeESKF')


def test_connection_defaults_can_be_set_without_editing_source():
    env = dict(os.environ, N300_HOST='example-s600', N300_USER='imu', N300_DEVICE='/dev/imu-test')
    command = 'import json; from n300_imu.stream import DEFAULT_HOST,DEFAULT_USER,DEFAULT_DEVICE; print(json.dumps([DEFAULT_HOST,DEFAULT_USER,DEFAULT_DEVICE]))'
    result = subprocess.run([sys.executable, '-c', command], env=env, text=True, capture_output=True, check=True)
    assert json.loads(result.stdout) == ['example-s600', 'imu', '/dev/imu-test']


def test_relative_zero_matches_independent_rotation_composition():
    rng = np.random.default_rng(85)
    for _ in range(30):
        initial = Rotation.random(random_state=rng)
        current = Rotation.random(random_state=rng)
        q0 = np.roll(initial.as_quat(), 1)
        q1 = np.roll(current.as_quat(), 1)
        relative = Rotation.from_quat(np.roll(relative_quaternion(q0, q1), -1))
        assert (relative.inv() * (initial.inv() * current)).magnitude() < 1e-12
        assert angle_degrees(relative_quaternion(q0, mean_quaternion([q0, -q0, q0]))) < 1e-10

