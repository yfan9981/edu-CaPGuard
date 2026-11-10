"""Run one robot_v1 development episode; offline fake is the default."""
import argparse
from functools import partial
import json
from pathlib import Path

from cap_agents.llm_provider import (FakeProvider, ModelSettings, complete_deepseek,
                                    load_deepseek_config)
from cap_agents.robot_v1 import run_episode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provider', choices=('fake', 'deepseek'), default='fake')
    parser.add_argument('--response-file', type=Path, help='Offline fake raw response text')
    parser.add_argument('--env-file', type=Path, default=Path('.env'))
    parser.add_argument('--allow-paid', action='store_true', help='Authorize one real generation request')
    parser.add_argument('--output', type=Path, default=Path('runs'))
    args = parser.parse_args()
    settings = ModelSettings()
    if args.provider == 'deepseek':
        if not args.allow_paid:
            parser.error('DeepSeek requires --allow-paid to authorize one request')
        if args.response_file is not None:
            parser.error('--response-file is only valid for fake')
        try:
            config = load_deepseek_config(args.env_file)
        except (OSError, ValueError):
            parser.error('invalid DeepSeek configuration; check .env.example (values are not logged)')
        settings = ModelSettings(model=config['model'])
        provider = partial(complete_deepseek, api_key=config['api_key'], base_url=config['base_url'])
    else:
        if args.allow_paid:
            parser.error('--allow-paid is only valid for deepseek')
        text = (args.response_file.read_text(encoding='utf-8') if args.response_file is not None
                else '```python\npick_place("red block", (0.15, 0.0))\n```')
        provider = FakeProvider(text)
    directory, record = run_episode(provider, settings, provider_name=args.provider, output=args.output)
    print(f"{record['status']}: {directory / 'episode.json'}")
    print(json.dumps(record['outcome']))
    return 0 if record['status'] == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
