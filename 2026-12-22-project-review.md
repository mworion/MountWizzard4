# MountWizzard4 Project Review

- First version: 2026-12-22, commit `04f52deec`
- Updated: 2026-12-24, through commit `02fca3b632`
- Scope: simplicity, readability, effective code, architecture, Pythonic style, testability, CI
- Excluded: generated files in `src/mw4/gui/widgets`

## 1. Summary

**22 of 30 original findings are completed**, including all critical ones. CI runs the complete suite
on three platforms and enforces coverage. The irregular crash of the Ubuntu Python 3.12 job is corrected
locally, the CI run is pending. The layer rules hold without exceptions.

The first test-improvement batch uncovered additional defects, including three mount-safety issues.
B-1 through B-22 are corrected and covered by tests. Ubuntu CI for the latest changes is still pending.

| Area | Before | Now | Main open point |
|---|---|---|---|
| Simplicity | Good | **Very good** | - |
| Readability | Good | **Very good** | 720 test names use generated variant names (T-3) |
| Effective code | Good | **Very good** | Measurement data is copied on every sample (E-2) |
| Architecture | Good | **Very good** | Broad `AppProtocol` (A-3) |
| Pythonic style | Good | Good | Suppressed type errors (P-5) |
| Testability | Fair | Fair | 392 test functions without explicit checks (T-2) |
| CI | **Poor** | **Needs attention** | Confirm the correction of the Ubuntu 3.12 crash |

## 2. Measured state

Local checks ran on macOS with Python 3.14.

| Check | Before | Now |
|---|---|---|
| `ruff format --check src tests` | Pass | Pass |
| `ruff check src tests` | 1 error | Pass |
| `pyrefly check` | 0 errors, 51 suppressed | 0 errors, 58 suppressed |
| `lint-imports` | 7 kept, 19 ignored imports | 7 kept, **2** ignored imports |
| Unit tests | 5425 passed, 37 skipped | 5587 passed, 37 skipped (5614 collected) |
| Coverage | 99.99 %, gate failed | **100 %**, gate passed |

| Code metric (without generated widgets) | Before | Now |
|---|---:|---:|
| Functions | 2216 | 2193 |
| Functions with incomplete annotations | 29 | 0 |
| Functions longer than 50 lines | 7 | 7 |
| Lines using `Any` | 421 | 412 |
| Lines using `dict[str, Any]` | 93 | 97 |
| Lines using `self.app.` | 919 | 922 |

The number of suppressed type errors is higher, because about 200 accesses to the mount are type checked
since S-1. The nine new ones are caused by missing type information in skyfield.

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
| S-3 | Model run data in dictionaries, control flow by comparing message texts | `ModelPoint` and `PointStatus`, model files stay the same | `095ed5723` |
| S-4 | Nested dictionaries for windows, untyped addons | `ExternalWindow` and `dict[str, TabAddon]` | `face7af5c`, `b9491ed68` |
| S-5 | Repeated configuration code in `tabModel_BuildPoints.py` | Two tables and `QSignalBlocker` | `face7af5c` |
| S-6 | Three parallel command tables | One table with a `Reply` type | `4058b3815` |
| S-1 | 22 overloads, and shortcuts that returned `Any` for all mount values | Overloads and nine shortcuts removed, `dReg.mount.instance` is type checked | `9d58d9718` |
| S-2 | Three hand-written lists decided which polled mount values are kept | Frozen state objects, assigned in one step | `bd79e206a` |
| P-3 | 67 times `field(default=x)` in dataclasses | Written as `= x` | `6c23f220c` |
| P-4 | Type stubs were installed for users | Moved to the `dev` group | `b9491ed68` |
| T-1 | 48 blocks in 45 files turned broken fixtures into skipped tests | Removed, broken fixtures fail | `b9491ed68` |
| E-1 | Sorting by dome azimuth blocked the GUI and changed the target values in MW4 | Runs in a worker on a copy of the mount state; `targetLock` protects slews | `a00af0d5a` |
| E-3 | An exception locked the measurement mutex forever | Mutex removed, values are read before appending | `a00af0d5a` |
| T-6 | Five pytest markers were defined but never used | Removed | `6c23f220c` |
| T-5 | Failures in Windows-only tests stayed unnoticed | Solved by CI-1 | `03340783f` |

Corrected on the way: a missing image file stopped a model run forever, because the plate solver sent no
`imagePath`. The remote commands "boot mount" and "shutdown mount" raised a `KeyError` since
2026-06-09. They work again through `gui/utilities/mountPower.py`. Only the unit tests cover this; it
was not tested with a real mount.

The decision for E-1 was to keep asking the mount, because only the mount knows the pierside. The target
in the mount itself is therefore still changed while sorting. If the connection is lost, the points
now stay unsorted; before, they were all removed.

### CI status

Ubuntu with Python 3.12 failed irregularly: `4f1d3d4ba` and `9b5bfe7b0` failed, `c59adb1db` passed. The cause
is a crash in PySide6: tests leave unreferenced pyqtgraph items, and the automatic garbage collection
destroyed them while Qt was constructing another item. This gave a segmentation fault. The error `'list' object
has no attribute 'addActions'` in `4f1d3d4ba` probably has the same cause. The crash was reproduced on macOS with
Python 3.12.

`tests/unit_tests/conftest.py` now collects garbage only between the test modules. With Python 3.12, a group of
four test directories crashed in 9 of 12 runs before and in 0 of 15 runs after the change; the complete suite
passed 8 of 8 runs. The confirmation by Ubuntu CI is still pending.

The commits `91f7f1fef`, `face7af5c` and `4058b3815` are red, because new files were missing in them.
CI reported this correctly. These commits cannot be used for `git bisect`. A look at `git status`
for untracked files before each commit avoids this.

Still open:

- The new nightly job is on `main` now, but has not run yet. The next scheduled run is at 03:00 UTC.
  The green nightly runs up to 2026-12-22 still belong to the old, empty job.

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

### E-2 Measurement data is copied on every sample (Medium)

`MeasureData.measureTask` calls `np.append` once per second for every channel. Each call copies the
complete array, which can grow to 172,800 values. The effect was not measured.

**Action:** use preallocated arrays with a write index, or a `deque(maxlen=...)` that is converted
only for plotting.

## 7. Pythonic style

Good: `pathlib`, dataclasses, enums, PEP 695 generics (`DeviceEntry[T]`), structural
protocols, `zip(strict=True)` and lazy logging are used well.

Possible improvements:

- **P-1 (Low):** replace `t = ...; t += ...; log.debug(t)` by one lazy logging call. Ruff `G004`
  does not detect the current form, and the text is built even when debug logging is off.
- **P-2 (Low):** iterate over `.items()` or `.values()` instead of keys followed by lookups, for
  example in `buildProgModel` and `generateRunIterator` in `modelRun.py`.
- **P-5 (Medium):** 47 of the inline suppressions are `missing-attribute`. Reduce them step by step,
  and review the disabled error kinds in `[tool.pyrefly]` per package.

## 8. Testability

### Strengths

- The test tree follows the source tree, and the suite is fast.
- Every test process gets its own working directory.
- `makeApp()` provides one shared, configurable test application.
- Deprecation warnings from `mw4` are treated as errors.
- Broken fixtures lead to errors.

### T-2 Many tests have no explicit check (High, ongoing)

A test without a check produces coverage, but does not notice an error. At the start, 1395 of 5099 test
functions (27 %) had no check. 40 files are done.

Batches one to four covered 32 files. The next eight files (KM relay, keypad driver, keypad window,
external windows, mount command, analysis, `qtHelpers`, `qtMain`) were first reported as completed although
71 of their tests still had no check. They are rewritten now: of 20 errors inserted into the source, the
old tests caught 3 and the new tests all 20.

Remaining: 392 tests without an explicit check in the AST scan. The scan counts `assert`,
`assert_*` calls and `pytest.raises`; it can miss checks in helpers. The earlier counts came from
stricter or less complete scans and are not directly comparable. No source file is changed merely
to make a test pass.

### T-3 Test names do not explain the case (Medium, ongoing)

Handled together with T-2. Names follow `test_method_expectedBehavior`, cases with the same structure use
`pytest.mark.parametrize`. The numbers are gone everywhere. A scan currently finds 720 names containing
the generated labels `variantA` or `variantB`; these names still do not explain the case and need
real case names.

### T-4 Shared state in module fixtures (Medium)

Most fixtures have module scope, as the project rules require. Tests change the shared object, so
results can depend on the order. Keep module scope for expensive Qt windows, but consider function
scope for pure logic classes. This would need a change of the project rule.

## 9. Suspected errors found by the new tests

"Checked" means confirmed by a second reading of the source. Corrections are marked below; none has been
verified against a real device.

### Can move the mount in an unexpected way

| No. | Location | Error | State |
|---|---|---|---|
| B-1 | `tabMount_Move.py:301, 316` | `setRA` and `setDEC` do not store the entered values. "Slew to RA/DEC" always uses 0h / 0 deg. Since `f449cecbd` (2026-01-09) | **Corrected 2026-12-22** |
| B-2 | `hemisphereDraw.py:405` | Closing the align dialog with the window button returns -1. This is handled as "polar", and the mount slews | **Corrected 2026-12-22** |
| B-3 | `trackControl.py:34` | If unparking fails, the mount still gets the command to slew to the satellite | **Corrected 2026-12-22** |

### Wrong function or display

| No. | Location | Error | State |
|---|---|---|---|
| B-4 | `imageW.py:310` | `imageFileNameOld` is never set. Aborting an exposure clears the image path | **Corrected 2026-12-22** |
| B-5 | `imageW.py:177` | The device entry is tested instead of its `stat`. Expose stays enabled without a camera | **Corrected 2026-12-22** |
| B-6 | `imageW.py:203`, `tabModel_BuildPoints.py:346` | Cancelling file dialogs replaces or reloads files | **Corrected 2026-12-22** |
| B-7 | `tabImage_Manage.py:227` | Cancelling gain or offset list dialogs raises `ValueError` | **Corrected 2026-12-22** |
| B-8 | `tabImage_Manage.py:183` | The vertical binning limit uses the horizontal value | **Corrected 2026-12-22** |
| B-9 | `tabModel_Manage.py:124` | Error angles are converted twice | **Corrected 2026-12-22** |
| B-10 | `tabModel_BuildPoints.py:192` | DSO defaults are RA/DEC 0 instead of mount coordinates | **Corrected 2026-12-22** |
| B-11 | `tabModel_BuildPoints.py:150` | Odd columns are corrected only in the display | **Corrected 2026-12-22** |
| B-12 | `tabMount_Sett.py:265, 271` | "Location set" is shown even if the mount rejects it | **Corrected 2026-12-22** |
| B-13 | `tabSat_Track.py:104` | Profile changes connect `timebaseChanged` again | **Corrected 2026-12-22** |
| B-14 | `tabSat_Track.py:212, 267` | Unknown satellites leave the previous passes visible | **Corrected 2026-12-22** |
| B-15 | `hemisphereDraw.py:88, 216, 284` | Build-points edit state stays active or stale | **Corrected 2026-12-22** |
| B-16 | `imageW.py:243, 247, 290` | Invalid images, disabled options and SOLVE status | **Corrected 2026-12-22** |
| B-17 | `tabImage_Manage.py:135, 283, 325` | List display, filter preselection and focuser targets | **Corrected 2026-12-22** |
| B-18 | `mountSettings.py:100, 168` | Horizon limit and switch preselection use wrong values | **Corrected 2026-12-22** |
| B-19 | `gPlotBase.py:135` | Contour lines of constant data divide by zero when the color is selected, because minimum and maximum are equal | **Corrected 2026-12-22** |
| B-20 | `messageW.py:27` | The message window ignores the title it is given and always shows "Message" | **Corrected 2026-12-22** |
| B-21 | `videoBase.py:98` | If grabbing a frame fails, the video stops without a message, but the window still shows it as running | **Corrected 2026-12-22** |
| B-22 | `qtMain.py:137` | `setWindowTitle` only sets the title bar, so `windowTitle()` is empty. Screenshots have no window name, and saving all windows can overwrite files within the same second | **Corrected 2026-12-22** |

## 10. Repository hygiene

- Test data takes about 89 MB, including three FITS files of 18 MB each. The local `.git` directory is
  1.2 GB. Smaller or generated FITS files would speed up every checkout.
- Dependabot reports updates for `/doc` only (#427 is merged). There is no configuration for the
  application itself, although many dependencies are pinned exactly.

## 11. Roadmap

Size describes the scope of the change, not a duration.

| Step | Findings | Size | Result |
|---|---|---|---|
| 1 | Confirm the Ubuntu Python 3.12 correction in CI | Small | Reliable cross-platform results |
| 2 | Test with a real mount and dome, check the first nightly run | Small | See the checklist below |
| 3 | T-2 and T-3, remaining files | Large | Tests notice errors |
| 4 | Check remaining stress tests before adding them to the nightly job | Medium | Window handling is tested every night |
| 5 | T-4, A-3, E-2, P-1, P-2, P-5 | Ongoing | Improve when touching a module |
| 6 | Typed configuration with a schema version | Large | Defaults and migration in one place |
| 7 | Smaller FITS test files, Dependabot for the application | Optional | Faster checkout, visible updates |

Steps 4 and 6 come from `work_agent/2026-10-20_review_copilot_open.md`. The nightly job runs only one of
the eight stress test files. The October review reported failures
in the stress tests with `AttributeError`; the current state of the other seven files is not known.

### Tests with a real mount (step 2)

1. Sort by dome azimuth with many points: the window stays usable, the order is correct.
2. Slew, park and sync an image while sorting is running: the mount moves to the right position.
3. Lose the connection while sorting: the points stay in the list.
4. Send the remote commands "boot mount" and "shutdown mount".
5. Check that pointing and setting values update, also after a reconnect (S-2).
6. Track a satellite and slew from the hemisphere window (S-1).
7. Build a model with retries, include a point that cannot be reached, then save and load it (S-3).

### Completed roadmap steps

- T-2 and T-3 fifth batch: KM relay, keypad, external-window, mount-command, analysis and Qt utility test modules now have real checks and clear names
- T-2 and T-3 fourth batch: plot, seeing-weather, simulator, hemisphere, setting-device, image-stat, message and video test modules now have real checks and clear names
- T-2 and T-3 third batch: satellite, astro, dome, weather, image and model test modules now have real checks and clear names
- Dew point at 0% humidity is 0, without NumPy NaN warnings
- T-2 and T-3 second batch: eight test modules now have real checks and clear names
- B-1 through B-22 corrected and covered
- Eight test files with real checks and clear names (T-2 and T-3, first batch)
- Typed model points with a status enum (S-3)
- CI reliable, coverage gate active, `reviewed` merged to `main`
- Retry logic (S-3, first part) and measurement mutex (E-3)
- Sorting by dome azimuth in a worker (E-1)
- State objects for polled mount values (S-2)
- Typed device access without overloads (S-1)
- Simple dataclass defaults (P-3) and unused test markers (T-6)
- Widget list in `tasks.py` replaced by a search for `.ui` files, generated test files ignored by git

## 12. Status of the review from 2026-12-01

| Earlier finding | Status today |
|---|---|
| Composition root in `base` | Done, A-1 |
| `DeviceRegistry` responsibilities | Done with S-1; splitting it into four classes is not needed |
| String-keyed dictionaries | Done, S-3 and S-4 |
| Broad `AppProtocol` | Partly done, see A-3 |
| Declarative GUI registries | Done, S-4 and S-5 |
| Oversized modules | Not needed; `alignstars.py` contains only data |
| Worker lifecycle | No action needed; `tpool.py` is sufficient |

## 13. Limits of this review

- Findings are based on static checks, local test runs, selected core modules and CI logs. Not every
  source file was read line by line.
- Runtime behavior with a real mount, ASCOM or INDI devices was not tested.
- E-2 comes from reading the code and was not measured. E-1 was tested with simulated mount replies only.
