# Contributing to GROMACS-GUI

Thank you for contributing to **GROMACS-GUI**!

## Development Workflow

1. Fork and clone the repository.
2. Create a focused branch for your change (`feat/...` or `fix/...`).
3. Run the local test suite (Python):

   ```bash
   python -m pytest -v
   ```

4. Ensure there are no hardcoded local paths, tracked build artifacts, or credential leaks.
5. Open a Pull Request describing the motivation, verification output, and any scope boundaries.

## Code & Release Standards

- Keep changes small, well-tested, and cross-platform where applicable.
- Match existing code style and preserve unrelated documentation/comments.
- Update `README.md`, `CHANGELOG.md`, and `docs/` when changing public behavior or versions.
