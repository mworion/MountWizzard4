# MountWizzard4 Project Review

- First version: 2026-12-22, commit `04f52deec`
- Updated: 2026-12-22, commit `b9491ed68` (branch `reviewed`)
- Scope: simplicity, readability, effective code, architecture, Pythonic style, testability, CI
- Excluded: generated files in `src/mw4/gui/widgets`

## 1. Summary

**15 of 30 findings are completed**, including all critical ones. CI was the weak point and is now
reliable: it runs the complete suite on three platforms, enforces the coverage and fails when it
should. The layer rules hold without exceptions.

The open work is inside the application. The most important points are the blocking mount access when
sorting by dome azimuth (E-1), a likely error in the model retry logic (S-3), and mount data that is
copied by hand-written name lists (S-2).

| Area | Before | Now | Main open point |
|---|---|---|---|
| Simplicity | Good | Good | Typing code of `DeviceRegistry` (S-1), field lists (S-2) |
| Readability | Good | Good | Untyped model run data (S-3) |
| Effective code | Good | Good | Blocking mount I/O in the GUI thread (E-1) |
| Architecture | Good | **Very good** | Broad `AppProtocol` (A-3) |
| Pythonic style | Good | Good | `Any` weakens the typed device access (S-1, P-5) |
| Testability | Fair | Fair | About 27 % of the tests check nothing explicitly (T-2) |
| CI | **Poor** | **Good** | First run of the new nightly job, duplicated widget list |

## 2. Measured state

Local checks ran on macOS with Python 3.14.

| Check | Before | Now |
|---|---|---|
| `ruff format --check src tests` | Pass | Pass |
| `ruff check src tests` | 1 error | Pass |
| `pyrefly check` | 0 errors, 51 suppressed | 0 errors, 51 suppressed |
| `lint-imports` | 7 kept, 19 ignored imports | 7 kept, **2** ignored imports |
| Unit tests | 5425 passed, 37 skipped | 5435 passed, 37 skipped |
| Coverage | 99.99 %, gate failed | **100 %**, gate passed |

| Code metric (without generated widgets) | Before | Now |
|---|---:|---:|
| Functions | 2216 | 2226 |
| Functions with incomplete annotations | 29 | 28 |
| Functions longer than 50 lines | 7 | 7 |
| Lines using `Any` | 421 | 415 |
| Lines using `dict[str, Any]` | 93 | 90 |
| Lines using `self.app.` | 919 | 914 |

All 37 skipped tests have an explicit reason: Windows or Linux is needed, or (4 tests) the color
handling in `setupColorData` has to be fixed first.

## 3. Completed findings

| Finding | Problem | Result | Commit |
|---|---|---|---|
| CI-1 | Windows was green although 11 tests failed or had errors | One `pytest` call per platform, all 11 fixed | `03340783f` |
| CI-2 | Ubuntu was red: missing `libva-drm.so.2`, Ruff F402 | Library installed, variable renamed | `03340783f` |
| CI-3 | Install tests could not fail; Ubuntu 24.04 with Python 3.14 never installed the package | Failures count, Ubuntu tests the package instead of the source tree | `03340783f` |
| CI-4 | 100 % coverage was not enforced | Gate active on Ubuntu with Python 3.14 | `03340783f` |
| CI-5 | The nightly stress job tested nothing | 20 start/stop cycles without a mount | `03340783f` |
| CI-6 | No pull request runs, only Python 3.14, missing path filters, old PyPI version | All corrected; Ubuntu also uses Python 3.12 | `03340783f` |
| CI-7 | 13 test jobs, unused package build | 4 test jobs | `03340783f` |
| A-1 | Composition root in `base`, 17 layer exceptions | `mw4/deviceRegistry.py`, no exceptions | `91f7f1fef` |
| A-2 | `Connection` and `MountLink` depended on each other | Shared module `mountCommands.py` | `91f7f1fef`, `4058b3815` |
| S-4 | Nested dictionaries for windows, untyped addons | `ExternalWindow` and `dict[str, TabAddon]` | `face7af5c`, `b9491ed68` |
| S-5 | Repeated configuration code in `tabModel_BuildPoints.py` | Two tables and `QSignalBlocker` | `face7af5c` |
| S-6 | Three parallel command tables | One table with a `Reply` type | `4058b3815` |
| P-4 | Type stubs were installed for users | Moved to the `dev` group | `b9491ed68` |
| T-1 | 48 blocks in 45 files turned broken fixtures into skipped tests | Removed, broken fixtures fail | `b9491ed68` |
| T-5 | Failures in Windows-only tests stayed unnoticed | Solved by CI-1 | `03340783f` |

Corrected on the way: the remote commands "boot mount" and "shutdown mount" raised a `KeyError` since
2026-06-09. They work again through `gui/utilities/mountPower.py`. Only the unit tests cover this; it
was not tested with a real mount.

### CI status

All five workflows passed for commit `b9491ed68`: unit tests on Ubuntu, Windows and macOS, the install
tests and the PyPI tests.

The commits `91f7f1fef`, `face7af5c` and `4058b3815` are red, because new files were missing in them.
CI reported this correctly. These commits cannot be used for `git bisect`. A look at `git status`
for untracked files before each commit avoids this.

Still open:

- The new nightly job has not run yet. Scheduled jobs use the default branch, so it starts after the
  merge to `main`.
- `tasks.py` keeps its own widget list, while the packaging workflow reads all `.ui` files.

## 4. Architecture

### Strengths

- `gui > logic > mountcontrol > base` is checked by import-linter.
- Controllers and drivers do not know each other.
- Platform decisions go through `platformInfo`; only `bootstrap.py` also reads the machine type for the log.
- Mount communication uses one persistent link with deadlines, priorities and backoff.
- Connection generations prevent late worker results from reaching a new connection.
- Only `deviceRegistry.py` creates the mount and the drivers, outside of the four layers.

### A-3 Consumers receive the complete application (Medium)

Narrow protocols such as `HasDevices` exist, but 40 signatures still take `app: AppProtocol` and
only 15 use a narrow protocol.

**Action:** switch to the narrow protocol whenever a class is changed anyway. A separate large
refactoring is not worth the effort.

## 5. Simplicity and readability

### S-1 `DeviceRegistry` has much typing code and little benefit (High)

The class has 21 properties and 22 overloads. However, `DeviceEntry` returns `Any` for `signals`,
`data`, `obsSite`, `setting`, `model` and others. An expression such as `dReg.mount.obsSite` is
therefore not type checked at all.

**Action:**

1. Keep the properties and use `dReg.mount.instance.obsSite` where types matter.
2. Remove the mount-specific shortcuts from `DeviceEntry`; they fail for every other device.
3. Remove the overloads and keep `__getitem__(name: str)` for dynamic access only.

### S-2 Snapshot fields are listed by hand (High)

`MountDevice` copies `ObsSite` and `Setting` in a worker and copies the results back by using long
lists of attribute names, including private ones. A new field that is missing in the list is
silently never updated.

**Action:** put polled values in dataclasses, for example `PointingState` and `SettingState`. The
worker returns a new object, and the GUI thread replaces the old one in a single assignment. As a
first step, add a test that compares the lists with the attributes changed by the parsers.

### S-3 Model run data is an untyped dictionary (High)

`modelBuildData` is `dict[str, dict[str, Any]]` with more than 20 keys, filled in several steps.
Control flow also depends on text: `message.startswith("Slew not possible")` decides about retries.

This hides a likely bug: in `checkRetryNeeded` (`modelRun.py:271`), a point that cannot be reached has
`success = False`, so the method returns "retry needed". `generateRunIterator` then excludes exactly
these points. If no other point failed, the retry list is empty. Found by reading, not reproduced.

**Action:** add a `ModelPoint` dataclass and a status enum in `modelTypes.py`. Convert to a
dictionary only when saving. `ModelRunConfig` already shows the right style.

### What should stay as it is

- `alignstars.py` (830 lines) is a pure data table. Splitting it brings nothing.
- The camelCase naming is consistent and should not be changed.
- Long `__init__` methods that only connect widgets are acceptable.

## 6. Effective code

### Strengths

- `tpool.py` handles busy workers, reuse, exceptions and slow runs in one place.
- Cyclic mount polls are merged when one is already pending.
- Broad `except Exception` is limited to driver and worker boundaries.
- No use of `os.path`, `shell=True` or disabled TLS verification was found.

### E-1 Sorting by dome azimuth blocks the GUI (High)

`BuildPoint.sortDomeAz` calls `calcMountAltAzToDomeAltAz` for every point. Despite its name, this
method sends `setTargetAltAz` to the mount and waits for the reply. The call comes directly from the
GUI thread. With many points or a slow link the window freezes, and the target coordinates in the
mount are changed.

**Action:** run the sorting in a worker (`runnerSortDomeAz`) and rename the method so that the mount
access is visible. Check whether the geometry can be calculated locally without a target command.

### E-2 Measurement data is copied on every sample (Medium)

`MeasureData.measureTask` calls `np.append` once per second for every channel. Each call copies the
complete array, which can grow to 172,800 values. The effect was not measured.

**Action:** use preallocated arrays with a write index, or a `deque(maxlen=...)` that is converted
only for plotting.

### E-3 The measurement mutex has no visible purpose (Low)

`mutexMeasure` is only used inside `measureTask`, which is called by a Qt timer. If an exception
occurs, the mutex stays locked and recording stops without a message. Remove it, or use
`try`/`finally` if a second thread is planned.

## 7. Pythonic style

Good: `pathlib`, dataclasses, enums, PEP 695 generics (`DeviceEntry[T]`), structural
protocols, `zip(strict=True)` and lazy logging are used well.

Possible improvements:

- **P-1 (Low):** replace `t = ...; t += ...; log.debug(t)` by one lazy logging call. Ruff `G004`
  does not detect the current form, and the text is built even when debug logging is off.
- **P-2 (Low):** iterate over `.items()` or `.values()` instead of keys followed by lookups, for
  example in `buildProgModel` and `generateRunIterator` in `modelRun.py`.
- **P-3 (Low):** `field(default=x)` in dataclasses can be written as `= x`.
- **P-5 (Medium):** 49 of the inline suppressions are `missing-attribute`. Reduce them step by step,
  and review the disabled error kinds in `[tool.pyrefly]` per package.

## 8. Testability

### Strengths

- The test tree follows the source tree, and the suite is fast.
- Every test process gets its own working directory.
- `makeApp()` provides one shared, configurable test application.
- Deprecation warnings from `mw4` are treated as errors.
- Broken fixtures lead to errors.

### T-2 Many tests have no explicit check (High)

A syntax scan found 1417 of 5153 test functions (27 %) without `assert`, `raises`, `warns` or
`waitSignal`. Some are useful smoke tests, and helper functions may contain checks, so the number is
approximate. They still produce coverage without confirming behavior, which makes the 100 %
figure look stronger than it is.

**Action:** do not rewrite all of them. Add checks when a module is changed, starting with
`test_tabImage_Manage.py` (93), `test_tabSat_Track.py` (58) and `test_imageW.py` (56).

### T-3 Test names do not explain the case (Medium)

About 2300 tests end with a number, such as `test_genBuildFile_4`. A failure does not tell what is
broken. Use names such as `test_genBuildFile_keepsHorizonPoints`, and merge similar cases with
`pytest.mark.parametrize`, which is used only 85 times.

### T-4 Shared state in module fixtures (Medium)

Most fixtures have module scope, as the project rules require. Tests change the shared object, so
results can depend on the order. Keep module scope for expensive Qt windows, but consider function
scope for pure logic classes. This would need a change of the project rule.

### T-6 Unused markers (Low)

`slow`, `gui`, `logic`, `base` and `integration` are defined but never used in any test. Remove them.
The nightly job selects its test by file name and does not need them.

## 9. Repository hygiene

- Test data takes about 91 MB, mostly four FITS files of 18 MB each. The local `.git` directory is
  1.2 GB. Smaller or generated FITS files would speed up every checkout.
- `finals.data`, `finals2000A.all` and `watney-solve-config.yml` appear as untracked files below
  `tests/work`. Add them to `.gitignore` if they are generated.
- There is no Dependabot or similar configuration, although many dependencies are pinned exactly.

## 10. Roadmap

Size describes the scope of the change, not a duration.

| Step | Findings | Size | Result |
|---|---|---|---|
| 1 | Merge `reviewed` to `main`, check the first nightly run | Small | `main` is green again |
| 2 | S-3 (retry logic only), E-3 | Small | Likely error clarified, recording cannot stop silently |
| 3 | E-1 | Medium | No GUI blocking, target of the mount stays unchanged |
| 4 | S-2 | Medium | No mount value can be forgotten |
| 5 | S-3 (`ModelPoint`), S-1 | Large | Typed core data |
| 6 | T-6, P-3, widget list in `tasks.py`, `.gitignore` | Small | Less clutter |
| 7 | T-2, T-3, T-4, A-3, E-2, P-1, P-2, P-5 | Ongoing | Improve when touching a module |
| 8 | Smaller FITS test files, Dependabot | Optional | Faster checkout, visible updates |

Step 2 starts with a test that reproduces the retry case. Step 3 needs a decision first: calculate the
geometry locally, or keep the mount access and move it to a worker.

## 11. Status of the review from 2026-12-01

| Earlier finding | Status today |
|---|---|
| Composition root in `base` | Done, A-1 |
| `DeviceRegistry` responsibilities | Open; reducing the typing code (S-1) is more useful than four classes |
| String-keyed dictionaries | Partly done with S-4; S-3 is open |
| Broad `AppProtocol` | Partly done, see A-3 |
| Declarative GUI registries | Done, S-4 and S-5 |
| Oversized modules | Not needed; `alignstars.py` contains only data |
| Worker lifecycle | No action needed; `tpool.py` is sufficient |

## 12. Limits of this review

- Findings are based on static checks, local test runs, selected core modules and CI logs. Not every
  source file was read line by line.
- Runtime behavior with a real mount, ASCOM or INDI devices was not tested.
- E-1, E-2 and the retry error in S-3 come from reading the code. They were not measured or reproduced.
