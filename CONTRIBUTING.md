# Contributing to Synaptix

Contributions to documentation, testing,
retrieval quality and performance are welcome.

## Workflow

1. Fork the repository.
2. Create a feature branch.
3. Implement a focused improvement.
4. Add or update relevant tests.
5. Submit a pull request.

## Backend Tests

From the backend directory, using the project
Python environment, run:

    ../../venv/bin/python -m unittest discover -s . -v

## Guidelines

- Keep commits focused and descriptive.
- Never commit API keys or environment files.
- Avoid unnecessary paid API calls in tests.
- Document benchmark methodology and limitations.
- Preserve backward compatibility where possible.
