# Quality gates and CI

The hosted Python 3.12 workflow performs linting, compilation and the benchmark
scoring self-test. Ruff is pinned to the version used for local release checks.
The workflow uses read-only repository permissions and does not require private
runtime data, database credentials or model weights.

The complete integration suite requires initialized PostgreSQL, Qdrant and
local demo identities. It is run locally with `python -m pytest -q`; the live
benchmark additionally requires Ollama and the web server. Hosted static CI is
not a substitute for those integration checks.

`requirements.lock.txt` records dependencies from the development environment.
`python -m pip check` checks consistency of the installed environment, not a
clean-room installation. Fresh-machine bootstrap and cross-platform lock
portability have not been independently validated.
