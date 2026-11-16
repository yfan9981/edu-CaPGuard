"""Fixed candidate API/generation-prompt selections; no transport or execution."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROMPT_VERSIONS = {4: 7, 5: 8, 6: 9, 7: 11, 8: 13, 9: 15, 10: 20, 11: 22, 12: 23, 13: 24, 14: 25, 15: 26, 16: 28, 17: 29, 18: 30, 19: 31}


def generation_prompt(api_version: int, *, allow_archived: bool = False) -> tuple[int, Path]:
    """Select current generation; historical paths require an explicit opt-in.

    This returns a path only. Reading archived bytes still requires scoped user
    authorization; current experiment entry points never enable this option.
    """
    if type(api_version) is not int or api_version not in PROMPT_VERSIONS:
        raise ValueError('Unsupported candidate API/prompt selection')
    if type(allow_archived) is not bool:
        raise ValueError('allow_archived must be Boolean')
    if api_version != 19 and not allow_archived:
        raise ValueError('Archived generation settings are disabled; use current API19')
    version = PROMPT_VERSIONS[api_version]
    if api_version == 19:
        return version, ROOT/'prompts/candidate_lightweight_v17.txt'
    if api_version == 18:
        return version, ROOT/'prompts/archived/candidate_lightweight_v16.txt'
    if api_version == 17:
        return version, ROOT/'prompts/archived/candidate_lightweight_v15.txt'
    if api_version == 16:
        return version, ROOT/'prompts/archived/candidate_lightweight_v14.txt'
    if api_version == 15:
        return version, ROOT/'prompts/archived/candidate_lightweight_v12.txt'
    if api_version == 14:
        return version, ROOT/'prompts/archived/candidate_lightweight_v11.txt'
    if api_version == 13:
        return version, ROOT/'prompts/archived/candidate_lightweight_v10.txt'
    if api_version == 12:
        return version, ROOT/'prompts/archived/candidate_lightweight_v9.txt'
    if api_version == 11:
        return version, ROOT/'prompts/archived/candidate_lightweight_v8.txt'
    return version, (ROOT/'prompts/archived/candidate_lightweight_v6.txt' if api_version == 10 else
                     ROOT/'prompts/archived'/f'candidate_baseline_v{version}.txt')
