"""Trusted initial-TCP capture; real resets, no task actions or policy execution."""
from copy import deepcopy
import json

import pytest

from cap_agents.candidate_execution import candidate_initial
from experiments.baseline_contracts import SCORING_V5, evaluation_inputs
from softwares.verifier import pairing
from softwares.verifier.predicates import VerifierSetupError


TCP_FIELDS = {'tcp_capture_version', 'initial_tcp_m', 'initial_tcp_sha256'}


@pytest.fixture(scope='module')
def data():
    return evaluation_inputs(scoring_version=SCORING_V5)[1]


@pytest.fixture(scope='module')
def captured(data):
    return pairing.capture_inputs(data, 'O01', reset_id='tcp-extension', api_version=9,
                                  include_tcp=True)


def test_measured_tcp_uses_world_tool_frame_without_changing_scene(data, monkeypatch):
    original = pairing.capture_public_snapshot
    measured = {}

    def capture_public(scene, **options):
        before = pairing.hash_record(candidate_initial(scene))
        measured['tcp'] = list(pairing.p.getLinkState(scene.robot.body, scene.robot.tool,
            computeForwardKinematics=True, physicsClientId=scene.client)[4])
        result = original(scene, **options)
        assert pairing.hash_record(candidate_initial(scene)) == before
        measured['initial_sha256'] = before
        return result

    monkeypatch.setattr(pairing, 'capture_public_snapshot', capture_public)
    result = pairing.capture_inputs(data, 'O01', reset_id='measured-tcp', api_version=9,
                                    include_tcp=True)
    assert result['status'] == 'captured'
    assert result['tcp_capture_version'] == pairing.TCP_CAPTURE_VERSION == 'verifier-tcp-capture-v1'
    assert result['initial_tcp_m'] == measured['tcp']
    assert result['initial_tcp_sha256'] == pairing.hash_record(measured['tcp'])
    assert result['initial_sha256'] == measured['initial_sha256']
    assert set(result['initial']) == {'objects', 'joints'}
    assert not (TCP_FIELDS & set(result['public_snapshot']))


def test_default_capture_keeps_legacy_fields_and_reset_bindings(data, captured):
    legacy = pairing.capture_inputs(data, 'O01', reset_id='tcp-extension', api_version=9)
    assert not TCP_FIELDS.intersection(legacy)
    assert set(captured)-set(legacy) == TCP_FIELDS
    assert legacy['initial_sha256'] == captured['initial_sha256']
    assert legacy['public_input_sha256'] == captured['public_input_sha256']
    assert pairing.validate_capture(legacy, data, 'O01', api_version=9) == legacy


def test_tcp_capture_survives_json_roundtrip_and_validation_returns_a_copy(data, captured):
    restored = json.loads(json.dumps(captured, allow_nan=False))
    checked = pairing.validate_capture(restored, data, 'O01', api_version=9)
    assert checked == captured
    checked['initial_tcp_m'][0] += .01
    assert checked['initial_tcp_m'] != restored['initial_tcp_m']


@pytest.mark.parametrize('missing', sorted(TCP_FIELDS))
def test_partial_tcp_extension_is_setup_error(data, captured, missing):
    changed = deepcopy(captured)
    del changed[missing]
    with pytest.raises(VerifierSetupError, match='TCP capture extension'):
        pairing.validate_capture(changed, data, 'O01', api_version=9)


@pytest.mark.parametrize('change', ['version', 'hash', 'position', 'nan', 'positive_inf',
                                   'negative_inf', 'bool', 'short', 'scalar', 'tuple'])
def test_invalid_tcp_extension_is_setup_error(data, captured, change):
    changed = deepcopy(captured)
    if change == 'version':
        changed['tcp_capture_version'] = 'unreviewed-version'
    elif change == 'hash':
        changed['initial_tcp_sha256'] = '0'*64
    elif change == 'position':
        changed['initial_tcp_m'][0] += .01
    elif change in ('nan', 'positive_inf', 'negative_inf'):
        changed['initial_tcp_m'][0] = float({'nan': 'nan', 'positive_inf': 'inf',
                                           'negative_inf': '-inf'}[change])
    elif change == 'bool':
        changed['initial_tcp_m'][0] = True
    elif change == 'short':
        changed['initial_tcp_m'].pop()
    elif change == 'scalar':
        changed['initial_tcp_m'] = .2
    else:
        changed['initial_tcp_m'] = tuple(changed['initial_tcp_m'])
    with pytest.raises(VerifierSetupError, match='TCP capture extension'):
        pairing.validate_capture(changed, data, 'O01', api_version=9)


@pytest.mark.parametrize('include_tcp', [1, None, 'true'])
def test_invalid_tcp_capture_option_fails_before_building_scene(data, monkeypatch, include_tcp):
    monkeypatch.setattr(pairing, 'build_task_scene', lambda *_: pytest.fail('Scene built for invalid option'))
    with pytest.raises(VerifierSetupError, match='include_tcp must be a Boolean'):
        pairing.capture_inputs(data, 'O01', reset_id='bad-option', api_version=9,
                               include_tcp=include_tcp)
