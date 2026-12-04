# OpenIDE maintenance

## Development workflow

- Use the existing Hatch environments in `pyproject.toml` before installing tools
  or creating an environment. Run Hatch with `pyenv exec hatch <command>` to use
  the project's `.python-version` selection, even if the shell has not activated it.
- This project is typed. Run type checks after adding or modifying code:
  - `hatch run typing:check` (strict Pyright and mypy, all configured Python versions)
- Use Ruff for formatting and linting:
  - `hatch run lint:format`
  - `hatch run lint:check-format` (check without changing files)
  - `hatch run lint:check`
- Run the full test suite after modifying code:
  - `hatch run tests:run` (all configured Python versions)
- `hatch run qa:run` runs formatting checks, lint, type checks, and the full test
  suite on the latest configured Python version. It reports all check failures.
- Add or update tests when changing behaviour.
- Prefer small, focused functions. Always strive for a minimal and/or simple and
  elegant way to fix a problem rather than just trying to workaround it. That does
  typically mean that sometimes you will have to change the public API.

## Documentation changes

- Read the relevant documentation and specifications before changing public behaviour, interfaces or terminology.
- Keep documentation consistent with changes to public behaviour, configuration, interfaces, intended usage and agreed terminology.
- Use the installed Diátaxis `write-doc` skill in **update mode** for incremental documentation changes. Preserve the existing documentation architecture and classification. Do not initiate a documentation survey or planning workflow for routine maintenance.
- Apply the shared documentation voice when writing new content. Review the affected passages and their surrounding context before finishing, following the skill's editorial review instructions.
- Keep documentation changes proportional to the implementation changes. Preserve useful existing material and avoid unrelated rewrites.
- The documentation website uses Zensical. Make appropriate use of its authoring features, such as admonitions, content tabs and cross-references, where they improve understanding.
- If the documentation, specifications and implementation disagree, raise the specific discrepancy rather than assuming that the implementation defines the intended contract.

## Domain docs and specs

Before exploring the codebase or changing project behaviour or terminology, read
the [project glossary](ai-works/glossary.md) and the
[domain guidance](ai-works/docs/agents/domain.md).

For changes to project behavior or terminology, also read the relevant sections
of the [public contracts](ai-works/public-contracts.md) and any applicable specs
under `ai-works/` before making the change.

Before finishing, update affected references to reflect agreed changes to terms
or behaviour. Clarify wording or fill gaps where agreed decisions or evidence
establish the intended meaning. Keep edits minimal.

If the intended meaning is unclear or references conflict, leave them unchanged
and raise the specific question with the maintainer. Implementation alone does
not establish the contract.

## Brain

If a relevant brain is available in the context, follow its instructions and check
its index and material tagged `openide` before substantive work. Use it for project
decisions and lessons, and follow its save mode before recording anything. Use the
`openide` tag for this project; register it under the brain's rules before first use.

## Committing

Stage only the changes for the task and propose a detailed commit message.
Do not commit. This is particularly true for the implement skill that says to commit: DO NOT COMMIT.
Only commit on the brain are allowed.

## Agent skills

### Issue tracker

Before reading or writing tickets, specs or Wayfinder maps, read
`ai-works/docs/agents/issue-tracker.md`. Work is tracked locally in
`ai-works/.scratch/`.

### Triage labels

Before triaging tickets, read `ai-works/docs/agents/triage-labels.md`.
