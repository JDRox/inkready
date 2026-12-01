# Contributing

Thanks for looking. inkready is a small library, and the useful changes are ones a teacher or a printable maker would notice: a cleaner outline, a trim size KDP actually lists, a less surprising default.

## Setup

Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Checks the CI workflow runs:

```bash
ruff check .
ruff format --check .
pytest
```

`ruff format .` rewrites formatting. Please run it before pushing so CI is not the first formatter.

## Samples

The pictures in `examples/inputs` are original drawings made for this repository. They are covered by the same MIT licence as the code. Do not replace them with photographs you do not have the rights to publish.

Regenerate the committed outputs after a change that affects pixels:

```bash
python examples/generate_inputs.py
python examples/render_outputs.py
```

Open the PNGs. If a region that used to close now has a gap, or speckle comes back, that is a failed change even when the tests pass. The tests check structure (a circle stays a ring, dust is deleted, the PDF media box is exact). They do not score prettiness.

Output can shift by a pixel between OpenCV releases. The files in `examples/outputs` were produced with the versions noted in `examples/README.md`.

## Pull requests

- One behaviour change per pull request when you can.
- Describe what a page looks like before and after, not only which function moved.
- If you add a flag, document it in the README and give it a test that fails when the flag is ignored.
- Do not add badges, download counts, or a claim that the package is on PyPI until a release has actually been published.

## Releasing

Publishing is a maintainer action. The `Release` workflow (`.github/workflows/release.yml`) runs only on a tag that looks like `v1.2.3`. It does not run on `main` or on pull requests. It refuses to publish when the tag does not match `version` in `pyproject.toml`.

PyPI trusted publishing, so the workflow has no API token:

1. On PyPI, open the project `inkready` (create it if this is the first release) and go to **Publishing** → **Add a new pending publisher**.
   - Owner: `JDRox`
   - Repository: `inkready`
   - Workflow name: `release.yml`
   - Environment name: `pypi`
2. On GitHub, open **Settings → Environments** and create an environment named `pypi`. The name has to match the workflow and the PyPI publisher. A required reviewer on that environment stops a tag from publishing unattended.
3. Update `version` in `pyproject.toml` and add a section to `CHANGELOG.md`.
4. Tag the release commit and push the tag:

   ```bash
   git tag v0.1.0
   git push origin v0.1.0
   ```

The workflow tests, builds an sdist and a wheel, and uploads them with [PyPA's publish action](https://github.com/pypa/gh-action-pypi-publish) using GitHub's OpenID Connect token. Confirm the project name `inkready` is still free before the first upload.

Do not put a PyPI token in the repository or in Actions secrets for this workflow.
