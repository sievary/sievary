# Replaying the overnight environments

The table gives the upstream revisions used as main on December 5, 2026. The source under test is part of the result. A later replay against live main may produce a different decision. The wheel hashes identify the local Linux x86-64 artifacts. A fresh build can differ with the compiler and build dependencies.

| Package | Upstream source | Local main wheel, SHA-256 |
| --- | --- | --- |
| NumPy | [c8fa8d8](https://github.com/numpy/numpy/commit/c8fa8d8b9a58d4286e5d6d8865da6011c46d45cf) | `2ffc735f2e1f61da6398978213a3406c59dbecdc0b3404a6ef164263081cfded` |
| SciPy, initial pilot | [79534f6](https://github.com/scipy/scipy/commit/79534f609a31941fc6076542cf0916400f4ac44d) | `e090d8d8a9453439dfa48c9f2fa7d69f15e1fd15c971745c286223356ebee8a1` |
| SciPy, second batch | [8eb5fdd](https://github.com/scipy/scipy/commit/8eb5fdd42669e363b8c66ca89ef75a8235c13fe5) | `cbde949abadb786d23e2ca4c82659fc964dcb72461b84ebe76f40cb146aef90d` |
| pandas | [6a5ad6d](https://github.com/pandas-dev/pandas/commit/6a5ad6da25e7e16bc928db2102b9c5a2bae21275) | `ae71880868a04e5c5c9d00e1bbd4a6edbe1d249e4d7247b3a8ebe868da5cf2a4` |
| statsmodels, initial pilot | [64d1362](https://github.com/statsmodels/statsmodels/commit/64d1362e2ddc1519d11aad0eb9f17fb6fd00d677) | `c847acd724e5c1337e55ca9bf548f3bf4a460a2edb6366bb8674f635cfce6e69` |
| statsmodels, refreshed | [9ff9554](https://github.com/statsmodels/statsmodels/commit/9ff95549a1cf97c7eb9fd322836230d0f2d06e32) | `51a666bb5679f175d4963ee72982b7b037f3827eb84dbd451c4acb68acdf3d0e` |
| Xarray, pin and main | [3539ba4](https://github.com/pydata/xarray/commit/3539ba4f15850b2eb4ff5cff2e8ddc11feabf3da) | `be037a2bc071523e2d2b1f34349beb148ef28c11328fe00d98cc04b0ff93b403` |
| Dask, pin and main | [62beea4](https://github.com/dask/dask/commit/62beea4a7024b1ff384ddd8901c14463de45288d) | `8a0e84dae0f9f309b60e2bb8f243bff10595523bb3f763c2e22606e03f029f7f` |
| NetworkX, pin | [ca5b71c](https://github.com/networkx/networkx/commit/ca5b71c1ae9cc146dc0f16b3e796769da6502f06) | `fc9fc7d84f864e077d9ed21840fb190611b4529645d025fb65b137a0cb7d1616` |
| NetworkX, main | [b09a78d](https://github.com/networkx/networkx/commit/b09a78d3536eb08b0874abe621c22eb7771a5c7c) | `1f819ba5d41cdbc1c8c4325d1d9978c791dd1cfd0a734912ef532eb669e012a6` |

## Use the prepared installations

The following roots are relative to `$HOME/.cache/sievary-w5-20261205` unless given in full. Each contains the `sp` environment that the sandbox mounts read-only. Give the first root to `--review-root` and the second to `--main-review-root`.

| Cases | Pinned root | Main root |
| --- | --- | --- |
| SV-0001–0003, SV-0017–0022, SV-0033–0039 | `$HOME/sc-review` | `envs/numpy` |
| SV-0004–0006, SV-0023–0031, SV-0040–0050 | `$HOME/sc-review` | `snapshots/scipy-8eb5fdd42669e363b8c66ca89ef75a8235c13fe5` |
| SV-0007, SV-0008, SV-0013, SV-0032, SV-0051–0053 | `$HOME/sc-review` | `envs/pandas` |
| SV-0009–0012 | `historical/numpy-1.26.4` | `envs/numpy` |
| SV-0014, SV-0054–0057 | `verified/statsmodels-pinned` | `snapshots/statsmodels-9ff95549a1cf97c7eb9fd322836230d0f2d06e32` |
| SV-0015, SV-0016 | `historical/scipy-1.17.1` | `snapshots/scipy-8eb5fdd42669e363b8c66ca89ef75a8235c13fe5` |

The original SciPy installation remains at `envs/scipy`. For a new run, the helper resolves `current/<project>` to its revision-named snapshot when available. Each receipt records the resolved path and the upstream revision checked at run time. On the pilot machine, `rolling/scipy/build-head.sh FULL_REVISION` reuses the native object files and installs the refreshed wheel in a separate environment.

Statsmodels can expose a short or absent revision. Each trusted build receipt associates a clean, full-history source checkout with its wheel and installed distribution record. The runner verifies the installed file hashes and the wheel identity inside its sandbox. For any statsmodels case, the replay helper first looks for a prepared pin at `snapshots/statsmodels-<pinned_commit>/receipt.json`. Otherwise it tries the original pinned build, whose receipt must still match the candidate's declared revision. To repeat the historical G-test gate in a disposable checkout, run the following command.

```sh
builds="$HOME/.cache/sievary-w5-20261205"
.venv/bin/sievary reproduce candidates/SV-0014-g-test-zero-count \
  --review-root "$builds/verified/statsmodels-pinned" \
  --main-review-root "$builds/current/statsmodels" \
  --pinned-build-receipt "$builds/receipts/statsmodels-pinned.json" \
  --main-build-receipt "$builds/current/statsmodels/receipt.json"
```

To prepare another statsmodels revision, run the following on a build host with the upstream toolchain and runtime dependencies installed. Use a new destination. The helper checks source cleanliness, builds from the named commit and compares every installed wheel member with the archive before writing the receipt.

```sh
python3.14 calibration/build_statsmodels.py FULL_UPSTREAM_SHA NEW_REVIEW_ROOT
```

The expected result for this historical case is an exit code of 2 after an authenticated comparison. Read the receipt to distinguish the fixed-on-main result from an intake error. An inconclusive run exits 3.

## Recreate the Xarray, Dask and NetworkX environments

The following example prepares one snapshot. Use the manifest's full commit for the pinned run and check the current upstream revision for the main run. The replay helper uses `snapshots/<project>-<commit>` for the pin and resolves `current/<project>` for main. Both require their own build receipt. The two NetworkX wheels above both report version `3.7.1rc0.dev0`.

```sh
builds="$HOME/.cache/sievary-w5-20261205"
project=networkx
commit=ca5b71c1ae9cc146dc0f16b3e796769da6502f06
python3.14 calibration/build_review_wheel.py "$project" "$commit" \
  "$builds/snapshots/$project-$commit"
```

The builder checks the clean checkout before and after compilation. It verifies the runtime and test dependency archives against PyPI, installs them offline into a fresh environment, runs `pip check`, and compares installed project files with the source-built wheel. The dependency filenames, hashes and download URLs go in `dependency-wheels.json`. The project wheel and installed RECORD hashes go in `receipt.json`. G1 checks the imported distribution inside its sandbox.

The patch runner reads the pytest configuration and any repository-root `conftest.py` from the upstream commit. For Xarray and Dask, this places the patched module underneath the original pytest hooks. An Xarray test that reads the repository's `--run-network-tests` option and a Dask test that reads `--runslow` and the scheduler setting each failed without the hooks and passed with them loaded.

## Recreate the statsmodels patch-test environment

The pinned statsmodels wheel needs its runtime dependencies plus the pytest plugins named or used by its upstream configuration. The [30 wheel hashes](statsmodels-test-cp314-linux.txt) reproduce the pilot's dependency set on CPython 3.14, Linux x86-64. Each hash identifies an archive from the distribution's PyPI release. The statsmodels wheel itself comes from the authenticated source build.

Run from the repository root. Set `wheel` to the source-built wheel used for the candidate's G1 pin. On the pilot machine the following command selects that wheel and verifies its identity.

```sh
builds="$HOME/.cache/sievary-w5-20261205"
wheel=$(find "$builds/verified/statsmodels-pinned/wheel" -name 'statsmodels-*.whl')
echo "d79e3100a1d9f2de411ea741a6406d6da5ddd98669fb81dcbe4161211bb5a8bb  $wheel" | sha256sum -c -
root=$(mktemp -d)
python3.14 -m venv "$root/sp"
"$root/sp/bin/python" -m pip --isolated install --index-url https://pypi.org/simple \
  --only-binary=:all: --require-hashes -r calibration/statsmodels-test-cp314-linux.txt
"$root/sp/bin/python" -m pip --isolated install --no-index --no-deps "$wheel"
"$root/sp/bin/python" -m pip check
```

Pass `--review-root "$root"` to the G6 script when replaying a private copy with its G1 record. The prebuilt equivalent is `pinned-pytest/statsmodels-clean` under the pilot cache. Without the required pytest options and markers, the suite can fail during collection, before it exercises the patch.

## Check stable releases

The release builder resolves PyPI's current stable versions for the four projects, downloads binary wheels and their dependencies, and checks each archive hash against PyPI. It installs into a fresh environment and checks the four scientific distributions' installed files against their wheels. Each replay checks the loaded package, wheel identity and installed file hashes inside the sandbox. Use a Python version and platform for which all four projects publish wheels.

```sh
pilot=$(mktemp -d)
python3.14 calibration/build_releases.py "$pilot/releases"
.venv/bin/python calibration/check_releases.py "$pilot/releases" "$pilot/observations.json" {1..57}
```

The December 5 snapshot is `releases-4projects-20261205/` under the pilot cache. On NumPy 2.5.5, SciPy 1.18.1, pandas 3.1.2 and statsmodels 0.15.0, 46 of the 49 registry reproducers returned their discrepancy, two returned a correct result (SV-0001 and SV-0005), and one (SV-0048) raised `ValueError` before printing a measurement. All eight controls also ran. The check writes the observed result or execution error for every authenticated case and exits nonzero if any case lacks a measurement. A positive predicate still requires independent mathematical and API-contract review.

For the expanded pilot, run `python3.14 calibration/build_releases.py NEW_ROOT --projects numpy pandas scipy statsmodels xarray dask networkx`. Set `SIEVARY_RELEASE_ROOT` to that directory when running G5 and G7. Their default on the pilot machine is `releases-7projects-20261205/`. The three submitted Xarray examples reproduced on 2026.12.0, the parallel-edge example on NetworkX 3.7, and the correlation-bound example on Dask 2026.11.0. The private diagnostic inputs and release measurements are under `python-targets/inputs/` and `python-targets/releases-check.json` in the pilot cache.

## Rebuild from source

For another host, start from the full commit in the manifest for the pinned lane and check the current upstream main commit separately. Use a fresh checkout and a Python version the selected revision supports. NumPy 1.26.4 ran under Python 3.12. The current native wheels above ran under Python 3.14. Follow each project's build prerequisites. The SciPy example uses a C, C++ and Fortran toolchain with BLAS and LAPACK available under the indicated names.

```sh
git clone --recurse-submodules https://github.com/scipy/scipy.git scipy-source
git -C scipy-source switch --detach 79534f609a31941fc6076542cf0916400f4ac44d
git -C scipy-source submodule update --init --recursive
git -C scipy-source rev-parse HEAD
git -C scipy-source status --porcelain --ignore-submodules=none
python3 -m venv review/sp
review/sp/bin/python -m pip wheel --no-deps --wheel-dir wheels \
  -Ccompile-args=-j2 -Csetup-args=-Dblas=blas -Csetup-args=-Dlapack=lapack ./scipy-source
review/sp/bin/python -m pip install wheels/scipy-*.whl
sha256sum wheels/scipy-*.whl
```

Verify the checkout stayed clean and that the package imports from the installed review environment. The sandbox exposes system libraries under `/usr` and the selected environment under `/opt/env`. An interpreter symlink or runtime library in another home-directory path will be unavailable there. [Runner details](../pipeline/README.md)
