"""Offline shadow diagnostics never change production controller settings."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from experiments.diagnose_candidate_motion import diagnose_descent, diagnose_transfer, diagnose_missing_descent
from simulate_lab.task_scene import load_scene_specs

BATCH=Path(__file__).resolve().parents[1]/'runs/candidate-baseline-20261110T130752Z-78e1913e211f'


def saved(task):
    path=BATCH/'bridge-recovery-v1.1'/task/'execution.json'
    if not path.exists():
        pytest.skip('Retained local trial trace required for diagnostic integration')
    return json.loads(path.read_text())


def test_shadow_ik_reproduces_failed_target_without_changing_scene_or_input():
    source=saved('O01');before=deepcopy(source)
    result=diagnose_descent(load_scene_specs(),'O01',source)
    assert result['live_state_unchanged_by_shadow_analysis']
    original,extended,_=result['shadow_variants']
    assert original['position_error_m'] > .002
    assert extended['passes_original_fk_limits']
    assert extended['position_error_m'] <= .002
    assert source==before


def test_saved_transfer_reconstruction_distinguishes_lift_from_path_dip():
    result=diagnose_transfer(load_scene_specs(),'B03',saved('B03'))
    lift=next(row for row in result['samples'] if row['phase']=='lift')
    transfer=next(row for row in result['samples'] if row['phase']=='transfer')
    assert lift['object_com_m'][2]>lift['required_com_z_m']
    assert transfer['object_com_m'][2]<transfer['required_com_z_m']
    assert transfer['tcp_m'][2]<.11  # endpoints are both .20 m


def test_close_without_descent_keeps_fingers_above_object():
    path=BATCH/'RO01/execution.json'
    if not path.exists():
        pytest.skip('Retained local trial trace required for diagnostic integration')
    result=diagnose_missing_descent(json.loads(path.read_text()))
    assert result['minimum_finger_object_vertical_gap_m']>.05
