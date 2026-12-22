# Plan: finalize T-2 and T-3

Source: the remaining approximate findings in `../../2026-12-22-project-review.md`.

Scope:

- All test functions under `../../tests/unit_tests`.
- Remove the remaining numbered test names.
- Replace smoke-only test bodies with behavioral checks for state, stored values, emitted signals,
  return values, or call arguments.
- Do not change source code merely to make a test pass.
- Do not weaken existing assertions or platform coverage.

Process:

1. Use the module pair for each test file to identify the behavior of the tested methods.
2. Rename numbered tests with names that describe the input and expected result.
3. Add assertions or mocks that verify the behavior; merge identical parametrizable cases.
4. Update only test files unless a test exposes a real source defect.
5. Re-run each changed module, then the complete unit suite.
6. Run Ruff formatting and lint.

Completion criteria:

- No numbered test names remain. **Open: 1049 `variantX` names.**
- The repository-wide T-2/T-3 scanner reports zero findings. **Open: 397 tests.**
- Ruff passes.
- The complete unit suite passes with 100 % line and branch coverage.
