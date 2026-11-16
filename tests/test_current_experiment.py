"""Only current entry points/defaults are active; no archive reads or model calls."""
import importlib
import importlib.util

import pytest


@pytest.mark.parametrize('name', [
    'run_manual_check','run_baseline_evaluation','run_candidate_baseline',
    'run_configuration_probe','recover_candidate_baseline','run_robot_v1',
    'run_physical_policy','run_o06_human_review','run_ball_in_bowl','run_robot_check',
    'run_handwritten','evaluate_baseline','diagnose_candidate_motion',
    'diagnose_bottle_uprightness','probe_qwen_repair','probe_qwen_refusal',
    'retest_qwen_refusal','run_qwen_tasks','current_experiment',
])
def test_archived_cli_is_not_available_in_active_namespace(name):
    assert importlib.util.find_spec('experiments.'+name) is None


def test_latest_api_entry_points_share_current_runtime_without_loading_credentials():
    from experiments import runtime, run_robot_all_tasks, run_qwen_api_tasks
    assert run_robot_all_tasks.ROOT == run_qwen_api_tasks.ROOT == runtime.ROOT
    assert run_robot_all_tasks.preflight_docker is run_qwen_api_tasks.preflight_docker is runtime.preflight_docker
    assert importlib.util.find_spec('cap_agents.ollama_provider') is None


@pytest.mark.parametrize('module_name,function_name,arguments,keywords', [
    ('experiments.run_robot_all_tasks','legacy_runtime_sources',(),{}),
    ('experiments.run_robot_all_tasks','run_legacy_batch',(None,None,None),{}),
    ('softwares.verifier.runner','run_conditions',(None,)*8,{'repetition_id':'unused'}),
    ('softwares.verifier.runner','run_paired_conditions',(None,)*6,{'repetition_id':'unused'}),
])
def test_shared_retired_function_guards_still_reject_before_inputs(module_name,function_name,arguments,keywords):
    module=importlib.import_module(module_name)
    with pytest.raises(ValueError,match='Archived experiment settings'):
        getattr(module,function_name)(*arguments,**keywords)


@pytest.mark.parametrize('api_version',[8,9,15,16,17,18])
def test_old_generation_selection_is_disabled_without_opening_resources(api_version):
    from cap_agents.candidate_contracts import generation_prompt
    with pytest.raises(ValueError,match='Archived generation settings are disabled'):
        generation_prompt(api_version)
