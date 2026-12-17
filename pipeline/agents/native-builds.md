# Native patch verification

The G6 script rebuilds NumPy and SciPy when a fix changes compiled source. Use the ordinary entry point from the checkout root.

```sh
.venv/bin/python pipeline/agents/g6.py candidates/SV-0005-russell-rao-weights
.venv/bin/python pipeline/agents/g6.py candidates/SV-0022-complex-sign-magnitude
```

## Prepare the build host

The pilot runs on Linux x86-64 with a user systemd manager, Bubblewrap, Git, CPython at `/usr/bin/python3`, C and C++ compilers, and BLAS and LAPACK available to pkg-config under those names. SciPy also needs a Fortran compiler. An optional `fortran/gfortran-local` executable under the cache can select a host-specific compiler bundle. Its supporting files must reside in the same directory tree.

Set `SIEVARY_NATIVE_CACHE` to use a different cache. The default is `~/.cache/sievary/native`. Prepare binary dependencies for the interpreter that will build the wheel. The December pilot pins used the following wheelhouse.

```sh
cache="${SIEVARY_NATIVE_CACHE:-$HOME/.cache/sievary/native}"
mkdir -p "$cache/wheelhouse"
/usr/bin/python3 -m pip download --only-binary=:all: --dest "$cache/wheelhouse" \
    meson-python cython pybind11 pythran numpy ninja patchelf pytest hypothesis mpmath pytest-timeout
```

The gate reads the build requirements from the pinned upstream `pyproject.toml`. Different revisions may require different dependency versions. It records the wheelhouse hashes and the installed dependency list for each attempt. It fetches the registered upstream commit and submodules into a clean checkout on first use. All compilation, installation, and tests then run offline under resource limits.

## Read the evidence

Each attempt starts a new build directory and produces three wheels in sequence. The first uses pristine upstream code. The second adds the regression test. The third also applies the fix. Meson reuses unaffected object files between these three builds. Each wheel gets a separate installation. The script verifies the imported package path and full upstream revision before testing it. Each wheel records a digest for its compiled modules and lists any that changed from the pristine wheel.

The selected failing test IDs from the test-only wheel must pass on the fixed wheel. All previously passing neighbor IDs must remain passing, and new neighbor failures reject the patch. A collection or build failure leaves the scientific result inconclusive. The receipt records the upstream and submodule revisions, patch and wheel hashes, commands, runtime origins and test counts. Its hash and contents appear in the G6 evidence record. The local attempt directory retains compiler logs and JUnit XML.

## Cold replay

Both native and Python patch runs load pytest settings from the exact G1 pin. G6 reads the committed configuration from an identified upstream checkout, fetching the named revision if necessary. The script result records the source path, full commit and SHA-256. The packet retains the original bytes in `pytest-config/`. The baseline, selected pre-fix and post-fix runs, and neighboring tests use the same file, including `addopts`, strict markers and warning filters. Pytest discovers plugins in the isolated test environment. The runner redirects JUnit output to its receipt directory and disables the persistent test cache.

A passing native build keeps the pristine and fixed wheels in `$SIEVARY_NATIVE_CACHE/artifacts/<sha256>/<filename>` (the default cache is listed above). The temporary build and test-only wheel are removed. The cold-packet builder can use `native_replay.stage_native_wheels(g6_script_record, workdir)` to obtain the pristine and patched paths and a list of runtime dependency wheels. For SciPy the dependency is the exact NumPy wheel in its build receipt. The helper verifies the receipt digest and wheel bytes before publishing the complete `wheels/` directory inside the packet.

The reviewer runs the example from the report twice, using the Python version and platform indicated by the wheel tags. In a private scratch directory under the cold packet, install `wheels/base/*.whl` and the listed dependencies into a clean environment with `python -m pip install --no-index --no-deps`. Install `wheels/full/*.whl` and the same dependencies in a second clean environment. Record the actual outputs and package import paths for each. A missing or incompatible archive leaves the native replay unavailable.

## Python-only fixes

The same G6 entry point also tests Python fixes. It reads the pinned environment from G1 and checks its installed revision again in the sandbox. A project with a trusted build receipt, such as statsmodels, must also match its recorded wheel and installed file hashes. If the neighboring tests require extra dependencies, give `--review-root /path/to/prepared-root` to use another installation of the same authenticated package.

G6 tests a private package copy in its original installation layout. It checks the original, tests-only and fixed states offline. The receipt names the running revision and interpreter and includes the hashes of the JUnit files for all four pytest runs. The same selected failures must become passes, and every previously passing neighbor must keep its identity and pass. An incomplete collection or wrong runtime leaves the result inconclusive. The receipt lists pre-existing neighbor failures. A process that exits on a signal cannot establish a test outcome from missing or partial JUnit results. A G6 result establishes patch behavior at its tested revision. G1's separate main-branch result establishes the reproducer's behavior there.
