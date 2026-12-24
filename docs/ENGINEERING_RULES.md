# Engineering rules

## Repository content
- Commits and files carry human authorship only; no tool attribution trailers or tool names in code, docs or UI.
- No hardcoded secrets. Use `.env` (gitignored) and commit `.env.example`.
- No fake implementations presented as finished. Anything stubbed is labelled `STUB` in code and docs.
- Do not rewrite working code unnecessarily.
- Never touch another owner's directory. `ml/` belongs to Mukundh; `api/` and `web/` belong to Nikhil; `contracts/` and `docs/` are shared.

## Delivery
- Every task ends with tests that pass and a report.
- One branch per task, named `nikhil/<task>` or `mukundh/<task>`.
- Conventional commit messages.
- Rebase on `main` before opening a PR. Nikhil merges to `main`. Never force-push `main`.

## Toolchain and honesty
- Python 3.11, Node 22.
- Any metric is labelled "measured on synthetic data".
