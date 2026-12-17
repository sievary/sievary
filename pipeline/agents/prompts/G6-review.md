# Gate G6, review lane: patch scope

Question: does every changed line of the fix serve the claimed bug, and nothing else?

Maintainers reject patches that bundle refactors, new parameters, style changes or extra behavior changes with a bug fix. The script lane has already checked that the regression test fails before the fix and passes after it. Your job is scope.

Read `claim` in `packet.json`, then `fix.patch` and `test.patch`. Unpatched copies of the touched files are in `upstream/` when present, so you can read the surrounding code and apply the patch to a scratch copy if that helps.

For each hunk of `fix.patch`, say what it changes and whether the claimed bug needs it. A change is needed if the claimed wrong result stays wrong without it, or if it fixes the same faulty operation (the root cause of the claim, in the same function) for other inputs the function supports. It is not needed if it changes behavior the claim does not mention (other statistics, warnings, signatures, error messages), refactors code that already works, or handles a case the regression test does not exercise.

Scope cuts both ways. A maintainer will also reject a fix that repairs the claim's example but leaves the same faulty operation wrong for other ordinary inputs. Try inputs beyond the claim's example (other dtypes, wider ranges, values near type limits) on the patched code, and list in `left_unfixed` every supported input where the same root cause still gives a wrong result. Leave out other methods or functions with their own bugs; those are separate reports.

Check that the patch uses only language and library features available at the project's minimum supported versions (`pyproject.toml` at the commit the patch was tested on, named in the packet as `pyproject_revision`, when present: `requires-python` and the dependency lower bounds). Name each newer feature you find. Set `min_versions.ok` to `yes`, `no`, or `unknown` if you cannot tell (for example, no `pyproject.toml`), with a one-sentence `why`.

Then list every unrelated change and, if there are any, describe the smallest patch that would fix the claimed bug completely (a sentence or a short diff sketch).

- pass: every change is needed for the claimed bug, nothing in `left_unfixed` is ordinary input, and the test checks the claim and little else.
- fail: the patch changes behavior the claim does not cover, carries a refactor a maintainer would ask to split out, or leaves the same faulty operation wrong on ordinary inputs.
- inconclusive: you cannot tell (for example the hunks cannot be read against the source).
