"""Render the current API19 prompt without model or policy execution.

Run `python -m prompts.render_candidate_v17` from the repository root to inspect
the complete system prompt; add --write to refresh its materialized binding.
The registry documents positional policy functions; it is not a dispatcher,
validator or sandbox. Generation checks that rendered and bound bytes agree.
"""
import argparse
import json
from pathlib import Path

from cap_agents.workflow_policy_worker import BUILTINS, implicit_libraries, package_exports
from softwares.primitives.tabletop_motion import held_subgoal_m, position_tolerance_m
from softwares.verifier.policy_v2 import ENVIRONMENT_RULES, MOTION_PROFILE

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = ROOT/'prompts/candidate_lightweight_v17.template.txt'
MATERIALIZED_PATH = ROOT/'prompts/candidate_lightweight_v17.txt'
REGISTRY_PATH = ROOT/'softwares/primitives/registry.api19.json'
PROMPT_VERSION = 'candidate-api19-lightweight-v17'


def render_system_prompt() -> str:
    """Embed the registry and approved common rules in the current template.

    Return text only: no model, simulation, policy execution or file mutation.
    Registry parameter order is the policy API's positional argument order.
    """
    registry = json.loads(REGISTRY_PATH.read_text(encoding='utf-8'))
    if registry['api_version'] != 19:
        raise ValueError('The v17 proposal requires the API19 registry')
    motion = next(item for item in registry['primitives'] if item['name'] == 'move_tcp')
    spacing = held_subgoal_m(MOTION_PROFILE)
    tolerance = position_tolerance_m(MOTION_PROFILE)
    if (registry.get('motion_profile') != MOTION_PROFILE
            or registry.get('held_subgoal_m') != spacing
            or registry.get('position_tolerance_m') != tolerance
            or f'Held moves use <={spacing:.3f} m internal Cartesian subgoals' not in motion['description']
            or f'Position arrival and IK checks use a {tolerance:.3f} m tolerance' not in motion['description']):
        raise ValueError('Primitive controller description is stale; synchronize registry and controller')
    descriptions = []
    for primitive in registry['primitives']:
        arguments = ', '.join(primitive['parameters'])
        descriptions.append(f"- {primitive['name']}({arguments}) -> {primitive['returns']}: "
                            f"{primitive['description']}")
    exports = package_exports(19)
    builtins = ', '.join((*BUILTINS, 'str', 'isinstance'))
    bindings = ', '.join(name if name == module else name+'='+module
                         for name, module in implicit_libraries(19).items())
    language_reference = ('Built-ins: '+builtins+'.\nPrimitive libraries (ready to use, no import needed): '
                          +bindings+'.\nExplicit top-level imports remain optional: '+', '.join(exports)+'.')
    # Short scalar-module allowlists avoid implying arbitrary math/colorsys access.
    for module in ('math', 'colorsys'):
        language_reference += '\n'+module+': '+', '.join(sorted(exports[module]))+'.'
    replacements = {
        '{{environment_rules}}': ENVIRONMENT_RULES,
        '{{language_reference}}': language_reference,
        '{{primitive_descriptions}}': '\n'.join(descriptions),
    }
    system = TEMPLATE_PATH.read_text(encoding='utf-8')
    for marker, value in replacements.items():
        if system.count(marker) != 1:
            raise ValueError(f'Expected one template marker: {marker}')
        system = system.replace(marker, value)
    return system


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Refresh the materialized prompt offline')
    options = parser.parse_args()
    system = render_system_prompt()
    if options.write:
        MATERIALIZED_PATH.write_text(system, encoding='utf-8')
    else:
        print(system, end='')
