# String operations: API v7 / prompt v10

User-authorized development extension, 2026-11-11. Manual checks now default to
API v7 and prompt v10. API v4–v6 and their original prompts remain selectable.
Other runners retain their historical defaults. No historical result is rescored
or rewritten, and no new paid experiment is authorized by this change.

API v7 retains API v6 perception/manipulation and adds Python's `str(value)` and
zero-argument string `.lower()`. The worker rewrites lower calls to a trusted
helper that requires an exact Python string receiver before invoking the method.
Other string methods remain unsupported. Existing AST, container, resource,
loop/action/API and terminal error limits remain in force; no dependency or
image change is needed because worker source is supplied to the pinned container.

The prompt explicitly documents the additions. Every future paired condition
must select the same API/prompt version. Source bindings retain the selected
version and exact prompt/worker code. These are interface checks, not evidence
of physical task success or final benchmark performance.
