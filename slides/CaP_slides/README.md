# Code as Policies Slides

This directory retains the Bento authoring reference and sanitizer from the earlier Code as Policies presentation. The public CaPGuard decks are [the final presentation](../CaPGuard_slides_final.bento.html) and [Part 1](../CaPGuard_Part1.bento.html), with an [English speaking script](../CaPGuard_Part1_Script_EN.txt). Each deck remains editable as structured JSON inside one self-contained HTML file. Historical source/working decks named below are not bundled in this checkout.

## Quick Start

No package installation or build step is required.

1. Clone the repository and open it in VS Code.
2. Open [the final CaPGuard deck](../CaPGuard_slides_final.bento.html) in a current browser.
3. Use the Bento editor to inspect or edit the deck. Use presentation mode to review transitions, animations, and speaker notes.

The working deck is self-contained, so it can be opened directly from disk. A local web server is optional, not required.

## Repository Map

| File | Purpose |
| --- | --- |
| `slides/CaP_AI_Working.bento.html` | Earlier working deck; not bundled. |
| `slides/CaP_Original.bento.html` | Earlier original/source deck; not bundled. Preserve original records. |
| [sanitize_bento.py](sanitize_bento.py) | Removes the top-level `collab` object from the original and writes the working copy. |
| [SPEC.md](SPEC.md) | Presentation goals and editing requirements. |
| [AGENTS.md](AGENTS.md) | Bento authoring, validation, layout, and security reference. |

## Editing Rules

The document source of truth is the JSON inside the `script` block with `id="bento-doc"`.

- Edit only the JSON inside `#bento-doc`; leave the Bento HTML shell and compressed runtime unchanged.
- Preserve `docId` and existing slide and element IDs whenever possible. Stable IDs keep morph transitions working.
- Escape `<` as `\u003c` when writing HTML-embedded JSON so the JSON cannot terminate the script block.
- Keep text readable for a classroom. Prefer shortening crowded copy or using a chart/table instead of shrinking fonts.
- Preserve the existing visual language unless a change is intentional and agreed upon.
- When deleting content, remove its JSON object instead of hiding it with opacity, off-canvas positioning, or a cover shape.
- Keep changes focused. Report changed, added, and deleted slide or element IDs in the Pull Request description.

## Validate Before Sharing

Open the working deck in a browser and run this in the developer console:

```js
const result = window.bento.validate()
result.findings.filter((finding) => finding.severity !== "info")
```

Resolve errors and warnings before opening a Pull Request. Then page through every slide manually and check:

- text overflow and accidental overlap;
- chart and table rendering;
- morph transitions and other animations in presentation mode;
- speaker notes and links;
- editability of existing elements.

Validation is useful, but it does not replace looking at the rendered deck.

## Collaboration Workflow

Use a feature branch for each focused change:

```bash
git switch -c update/<short-description>
# edit and validate the deck
git diff --check
git add README.md ../CaPGuard_slides_final.bento.html
git commit -m "Describe the change"
git push -u origin update/<short-description>
```

Open a Pull Request with:

- a short summary of the presentation change;
- the affected slide IDs and element IDs;
- the output or result of `window.bento.validate()`;
- any visual review notes or known follow-up work.

Because a `.bento.html` file contains a large embedded runtime, resolve merge conflicts carefully. Keep the runtime and unrelated JSON unchanged, and prefer one person editing a given slide at a time.

## Security: Remove Collaboration Keys

Do not publish a deck containing collaboration credentials. In particular, never commit or paste a deck containing `collab`, `ownerPriv`, `writerPriv`, or `invite` values into GitHub issues, Pull Requests, chat, or AI tools.

The historical sanitizer requires the unbundled input, reads `slides/CaP_Original.bento.html`, removes its top-level `collab` object, and overwrites `slides/CaP_AI_Working.bento.html`:

```bash
python3 sanitize_bento.py
```

Review the command before running it: it uses fixed input/output paths and replaces the working copy. Afterward, verify that the working deck contains no collaboration object:

```bash
rg -n '"(collab|ownerPriv|writerPriv|invite)"' slides/CaP_AI_Working.bento.html
```

An empty result is expected. Removing keys after a live deck has already been shared does not revoke the old room; use Bento's key rotation controls if that has happened.

## Contribution Checklist

- [ ] Work on a feature branch.
- [ ] Edit the intended working deck, not the original archive.
- [ ] Preserve `docId`, stable IDs, and the Bento shell.
- [ ] Run `window.bento.validate()` and resolve non-info findings.
- [ ] Review every slide in the browser.
- [ ] Run `git diff --check`.
- [ ] Confirm no collaboration keys are present before pushing.
- [ ] Describe the affected IDs in the Pull Request.

## Troubleshooting

**The deck does not open:** use a current browser, and make sure you opened the `.bento.html` file rather than the Markdown documentation.

**The editor shows unexpected content:** confirm that you opened the intended public CaPGuard deck. Historical source/working filenames in this guide refer to the earlier presentation workspace.

**Validation reports a broken link or asset:** check the referenced slide ID or asset key in the same `#bento-doc` JSON block.

**A merge conflict affects the deck:** preserve the HTML shell and runtime, resolve the JSON deliberately, then reopen the file and validate the complete deck before committing.
