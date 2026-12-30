#!/usr/bin/env bash
# The checks of one system before publishing: pip install th-tool from the wheels as users do (pip picks the wheel of
# this system), the binary of the wheel found by th_tool, then every test of th-tool-python at the same tag.
# Used by .github/workflows/test.yml on the GitHub runners and by scripts/local-test.sh on the owner's Mac.
#   scripts/test-wheel.sh <version> <dir with the wheels> <dir with tests/ and requirements-test.txt of th-tool-python>
# The Python is $PYTHON (default: python), 3.13 as in the workflow.
set -euo pipefail
VERSION=$1; WHEELS=$(cd "$2" && pwd); TESTS=$(cd "$3" && pwd)
export VERSION
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
"${PYTHON:-python}" -m venv "$work/venv"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) PY=$work/venv/Scripts/python.exe ;; *) PY=$work/venv/bin/python ;; esac

echo "== pip install th-tool==$VERSION"
"$PY" -m pip install --quiet --disable-pip-version-check --no-index --find-links "$WHEELS" "th-tool==$VERSION"
"$PY" -m pip show th-tool | sed -n 1,3p   # sed reads it all: no broken pipe

echo "== the binary in the environment, found by th_tool"
"$PY" - <<'PY'
import os, sysconfig, th_tool as th
binary = th.find_binary()
print("find_binary:", binary)
same = os.path.normcase(os.path.dirname(binary)) == os.path.normcase(sysconfig.get_path("scripts"))
assert same, "not the binary of the wheel"
assert th.eval("1 + 2 * 3").text == "7"
first = th.run("--version").stdout.splitlines()[0]
print(first)
assert first.startswith(f"th-tool {os.environ['VERSION']} (native binary"), first
assert th.__version__ == os.environ["VERSION"], th.__version__
PY
"$PY" -m th_tool eval '2 * 21'

echo "== the tests of th-tool-python against the binary of the wheel"
"$PY" -m pip install --quiet --disable-pip-version-check -r "$TESTS/requirements-test.txt"
TH_TOOL_BIN=$("$PY" -c 'import th_tool; print(th_tool.find_binary())')
export TH_TOOL_BIN TH_TOOL_VERSION=$VERSION
( cd "$TESTS" && "$PY" -m pytest -q -p no:cacheprovider tests )
echo "== passed: th-tool $VERSION on $(uname -s) $(uname -m)"
