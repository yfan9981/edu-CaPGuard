"""Replay an M4 run directory offline under the same common execution controls."""
import argparse
import json
from pathlib import Path

from cap_agents.replay import run_replay


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_directory', type=Path)
    parser.add_argument('--output', type=Path, default=Path('runs'))
    args = parser.parse_args()
    directory, record = run_replay(args.run_directory, output=args.output)
    print(f"{record['status']}: {directory / 'manifest.json'}")
    print(json.dumps(dict(outcome=record['outcome'], comparison=record.get('comparison'))))
    comparison = record.get('comparison') or {}
    matched = (comparison.get('final_state', {}).get('matches') is True
               and comparison.get('outcome_matches') is True and comparison.get('status_matches') is True)
    return 0 if matched else 1


if __name__ == '__main__':
    raise SystemExit(main())
