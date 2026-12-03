# AI Studio Bootcamp — H Nidhish Sheka

My work for the VB Technologies AI Studio 30-day bootcamp. One folder per day.

## Setup

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/nidhishsheka/ai-studio-bootcamp.git
cd ai-studio-bootcamp
uv venv --python 3.12
source .venv/bin/activate          # Windows: .venv\Scripts\activate
uv pip install -e .
cp .env.example .env               # then fill in your own keys
pytest                             # run all tests
```

## Conventions

- Work on a branch, never directly on `main`: `feat/day02-tickets`, `fix/...`
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `docs:`, `chore:`, `test:`
- Every change lands through a reviewed pull request
- Secrets live only in `.env` (git-ignored); `.env.example` lists the variable names
- Synthetic data only
