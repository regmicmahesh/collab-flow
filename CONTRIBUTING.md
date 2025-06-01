# Contributing to CollabFlow

Thank you for contributing! Please follow these rules strictly.

## Branch Naming Convention

All branches **must** follow this format:

```
<type>/<ticket-id>-<short-description>
```

Where `<type>` is one of:
- `feat/` — new feature
- `fix/` — bug fix
- `docs/` — documentation only
- `refactor/` — code refactoring (no behavior change)
- `test/` — adding or updating tests
- `chore/` — maintenance, dependencies, CI

And `<ticket-id>` is the Linear issue ID (e.g., `CF-123`).

**Examples:**
- `feat/CF-42-add-webhook-support`
- `fix/CF-108-null-pointer-in-parser`

Branches not following this convention will be rejected by CI.

## Commit Message Format

We use [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <description>

[optional body]

[optional footer]
Ticket: CF-XXX
```

**Types:** `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `perf`, `ci`

Every commit **must** include a `Ticket: CF-XXX` footer referencing the Linear issue.

## Pull Request Requirements

1. **Use the correct PR template** — we have separate templates for features, fixes, and docs.
2. **All sections in the template are mandatory** — do not remove any sections.
3. **Link the Linear ticket** in the PR body.
4. **All CI checks must pass** before requesting review.
5. **At least 2 approving reviews** are required to merge.
6. **Squash merge only** — we maintain a linear history on `main`.
7. **No force-pushes** to `main` or `develop`.

## Code Review Checklist

Reviewers will verify:
- [ ] Tests added/updated for the change
- [ ] No decrease in code coverage (minimum 80%)
- [ ] Type hints on all public functions
- [ ] Docstrings on all public functions and classes
- [ ] No `TODO` or `FIXME` without a ticket reference
- [ ] Database migrations included if schema changed
- [ ] API docs updated if endpoints changed

## CI Pipeline

The following checks run on every PR:

| Check | What it does | Must pass? |
|-------|-------------|------------|
| `lint` | Runs `ruff` and `mypy` | Yes |
| `test` | Runs `pytest` with coverage | Yes |
| `coverage` | Enforces 80% minimum coverage | Yes |
| `branch-name` | Validates branch naming convention | Yes |
| `commit-lint` | Validates commit message format | Yes |
| `pr-template` | Ensures PR template sections are filled | Yes |
| `security` | Runs `bandit` security scan | Yes |
| `docs` | Checks API docs are up-to-date | Warning only |

## Protected Branches

- `main` — production. Requires 2 reviews, all CI green, linear history.
- `develop` — integration branch. Requires 1 review, CI green.
- Direct pushes to `main` and `develop` are **blocked**.
