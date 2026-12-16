# Contributing

We'd love to accept your patches and contributions to this project. There are just a few small 
guidelines you need to follow.

## Guidelines
1. Write your patch
1. Add a test case to your patch
1. Make sure that all tests run properly
1. Send your patch as a PR

## Installation

Install the base package with:
```
uv add wandatoolbox
```

Install the dashboard example dependencies with:
```
uv add "wandatoolbox[dashboard]"
```

## Development and testing

Install the development tools and run the test suite with:
```
uv sync --group dev
uv run pytest
uv run ruff check .
```

Build the documentation with:
```
uv sync --group docs
uv run sphinx-build -b html docs docs/_build/html
```

For a docs-only environment (including on Linux, where PyWanda is unavailable):
```
uv sync --locked --only-group docs
uv pip install --python .venv --no-deps .
uv run --locked --no-sync sphinx-build -W -b html docs docs/_build/html
```

Build the package distributions with:
```
uv build
```

## Creating a release

Update the project version with uv, update the changelog, and create a matching version tag:
```
uv version --bump patch
git add pyproject.toml CHANGELOG.md
git commit -m "Release v<new-version>"
git tag v<new-version>
git push origin <branch> --tags
```
GitHub Actions runs tests, linting, and a documentation build on pushes. Tagged pushes build and publish distributions to TestPyPI and PyPI.

## Development roadmap (Todo)
functionality for first official release:
- [x] syschar plot implementation
- [x] image plot implementation
- [x] text plot implementation
- [x] table plot implementation
- [x] Monte-carlo scripts
- [ ] unit testing
- [ ] tox testing
- [ ] Goal seek algorithm
- [ ] parameter script read input, run,read output
- [ ] calibration routine (goalseek?) for scalar, multiple scalar, timeseries
- [ ] calibration for multiple parameters? 
- [ ] Simple optimization (1 parameter, 1 output?)
- [ ] Valve characteristic creation and data import in Wanda
- [ ] Pump characteristic creation and data import in Wanda
- [ ] Epanet scripts and skeletonizer functions
- [ ] Any other future developments ??
