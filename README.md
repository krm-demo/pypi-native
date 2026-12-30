# krm-demo/pypi-native

[th-tool docs](https://github.com/krm-demo/core-utils/tree/main/th-tool#readme) · [core-utils](https://github.com/krm-demo/core-utils) · [th-tool-native](https://github.com/krm-demo/th-tool-native) · [homebrew-native](https://github.com/krm-demo/homebrew-native) · [scoop-native](https://github.com/krm-demo/scoop-native) · [linux-native](https://github.com/krm-demo/linux-native) · **pypi-native**

[th-tool](https://github.com/krm-demo/core-utils/tree/main/th-tool#readme) on [PyPI](https://pypi.org/project/th-tool/):
the native binary (no Java) and a small Python API, `import th_tool as th`. In Jupyter an SVG result shows as a
picture.

```bash
pip install th-tool
python -c 'import th_tool as th; print(th.eval("1 + 2 * 3"))'   # 7
th-tool --version                                              # the binary is a command of the environment too
```

The API, with examples: [th-tool-python in core-utils](https://github.com/krm-demo/core-utils/tree/main/th-tool-python#readme)
(`help(th)` has it all). The gallery as a notebook:
[th-tool-gallery.ipynb](https://github.com/krm-demo/core-utils/blob/main/examples/th-tool/notebooks/th-tool-gallery.ipynb).

| System | Wheel |
|---|---|
| Linux x64, arm64 (glibc 2.34+: Ubuntu 22.04+, Debian 12+, RHEL 9, Amazon Linux 2023) | `manylinux_2_34_x86_64`, `manylinux_2_34_aarch64` |
| macOS Apple silicon, Intel | `macosx_11_0_arm64`, `macosx_10_15_x86_64` |
| Windows x64 | `win_amd64` |

No wheel for Alpine (musl), Windows on ARM or Pyodide / JupyterLite (Python in a browser cannot start a program).
There the package from source works with th-tool on the JVM: `TH_TOOL_BIN` set to any executable of th-tool.

## How a version gets here

```
core-utils tag <v> (th-tool-python/) ──┐
th-tool-native release <v> (archives) ─┴─▶ publish.yml here ─▶ PyPI th-tool <v>
```

Nobody uploads by hand and nothing is built here: [publish.yml](.github/workflows/publish.yml) repackages.

1. **check**: the newest release of [th-tool-native](https://github.com/krm-demo/th-tool-native/releases) (or the
   version given) that is not on the index yet and whose core-utils tag has `th-tool-python/` (21.51.2 and newer).
2. **wheels**: [scripts/build-wheels.py](scripts/build-wheels.py) puts the Python package of that core-utils tag and
   the binary of each archive (checked against the checksums of the release) into five wheels; `twine check`.
3. **test**, on the five systems ([test.yml](.github/workflows/test.yml), [scripts/test-wheel.sh](scripts/test-wheel.sh)):
   `pip install th-tool==<v>` from those wheels in a fresh environment, `th_tool` must find the binary of the wheel
   and the version must match, then every test of th-tool-python at that tag (every function, every example of the
   help) against that binary.
4. **missing**, **retest**, **tested** ([scripts/test-gate.py](scripts/test-gate.py)): a system whose test job got no
   GitHub runner (it happens to `macos-latest`; only GitHub's annotation "The job was not acquired by Runner ..."
   counts) gets a second try. If that gets no runner either, a passed run on the owner's Mac counts, see below.
   Without one, the system is published as **not tested**, and the summary of the run names it. A test that ran and
   failed always blocks.
5. **publish**, only after the gate passed: trusted publishing (OIDC), no token anywhere; the environments `pypi` and
   `testpypi` take only `main`.
6. **installed**: [install.yml](.github/workflows/install.yml) runs `pip install th-tool==<v>` from the index itself
   on the five systems and checks the module, the command `th-tool` and `python -m th_tool` (the index may take a
   few minutes: it retries). Also by hand, for any version and index.

Started right after a release of th-tool-native by the GitHub App krm-demo-release-bot, and every 30 minutes as the
safety net. By hand: Actions → publish → Run workflow, with a version and `testpypi` or `pypi`. Real PyPI from the
schedule or the bot needs the repository variable `PUBLISH_PYPI=true`.
A pull request runs check, wheels and test for the latest release of th-tool-native and publishes nothing.

**A test run on the owner's Mac** (core-utils#282), when GitHub has no Mac runner: `scripts/local-test.sh <version>
--record`, run by the owner's session (no self-hosted runner: a pull request from a fork could run code on the Mac).
It takes the same inputs and runs the same scripts as the workflow, and writes `local-tests/<version>/<runner>.json`
on the branch `local-tests`: the version, the architecture, the archive of th-tool-native and its SHA-256, the
SHA-256 of the wheel it tested, the result. The gate takes it only for the same version, architecture and binary
(checked against the checksums of the th-tool-native release). It counts for the tests only: the wheels on PyPI are
always the ones built by the workflow.

A release is five wheels of ~32 MB. The project limit of PyPI is 10 GB (about 60 versions); the sync status of
th-tool-native warns at 8 GB, in time to ask PyPI for more.

## License

Apache License 2.0. The wheels carry th-tool's own `LICENSE` and `NOTICE` (from the archives of th-tool-native).
