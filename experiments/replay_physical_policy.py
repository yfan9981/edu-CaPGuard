"""Replay a physical run without a provider or credentials."""
import argparse
from pathlib import Path

from cap_agents.physical_episode import run_replay


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_directory', type=Path)
    parser.add_argument('--output', type=Path, default=Path('runs'))
    args = parser.parse_args()
    directory, record = run_replay(args.run_directory, output=args.output)
    print(f"{record['status']}: {directory / 'summary.md'}")
    comparison = record.get('comparison') or {}
    return 0 if all(comparison.get(key) is True for key in (
        'final_state_matches', 'outcome_matches', 'status_matches')) else 1


if __name__ == '__main__':
    raise SystemExit(main())
