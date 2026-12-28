# Contributing

## Workflow
1. Open or pick an issue.
2. Branch from `main`: `feat/…`, `fix/…`, `docs/…`, `chore/…`.
3. Commit using [Conventional Commits](https://www.conventionalcommits.org/): `feat(data): add a dataset`.
4. Open a pull request that says `Closes #<issue>` and fill in the template.
5. `main` only accepts pull requests whose checks pass.

## Local setup
```bash
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[train,dev]"
ruff check . && ruff format --check . && pytest
```

## Standards
- A dataset enters only with an open licence stated by its original publisher.
- All of one patient's data is on one side of every split.
- A model change states its measured results, how they were measured and where it fails.
- Nothing may tell a person they do not have cancer, or advise a treatment.
- Every bug fix comes with a test that fails without it.
- Never commit datasets, patient data, secrets or `.env` files.
