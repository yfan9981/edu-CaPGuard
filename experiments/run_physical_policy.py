"""Run one contained physical policy; fake response is the offline default."""
import argparse
from functools import partial
from pathlib import Path

from cap_agents.artifacts import ROOT
from cap_agents.llm_provider import FakeProvider, ModelSettings, complete_deepseek, load_deepseek_config
from cap_agents.physical_episode import run_episode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provider', choices=('fake', 'deepseek'), default='fake')
    parser.add_argument('--response-file', type=Path)
    parser.add_argument('--env-file', type=Path, default=Path('.env'))
    parser.add_argument('--allow-paid', action='store_true', help='Authorize one real request, no retries')
    parser.add_argument('--output', type=Path, default=Path('runs'))
    args = parser.parse_args()
    settings = ModelSettings()
    if args.provider == 'deepseek':
        if not args.allow_paid or args.response_file is not None:
            parser.error('DeepSeek requires --allow-paid and no --response-file')
        try:
            config = load_deepseek_config(args.env_file)
        except (OSError, ValueError):
            parser.error('invalid DeepSeek configuration; values are not logged')
        settings = ModelSettings(model=config['model'])
        provider = partial(complete_deepseek, api_key=config['api_key'], base_url=config['base_url'])
    else:
        if args.allow_paid:
            parser.error('--allow-paid requires --provider deepseek')
        path = args.response_file or ROOT / 'experiments/examples/physical_approach_response.txt'
        provider = FakeProvider(path.read_text())
    directory, record = run_episode(provider, settings, provider_name=args.provider, output=args.output)
    print(f"{record['status']}: {directory / 'summary.md'}")
    return 0 if record['status'] == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
