# Python conventions

Conventions for the Python code in [src/nilrt_snac/](../../src/nilrt_snac/).


## Public API

Each module declares the names it offers to the rest of the package in `__all__`.

* Put `__all__` right after the module's imports.
* List the names that other modules use, and the types of public values (e.g. `OpkgHelper`, the type of `opkg_helper`).
  The package's `__init__.py` lists what it defines: `Errors`, `SNACError`, `SNAC_DATA_DIR` and `logger`.
* Keep the list in `sorted()` order.
* A name that isn't in `__all__` is internal to its module, whether or not it starts with an underscore.
  Don't import it from another module; if it should be shared, add it to `__all__`.
  Tests may still use internal names.
* Don't use star imports (`from ... import *`).
* [test_public_api.py](../../tests/unit/test_public_api.py) checks that every module declares a sorted `__all__` of names it defines.


## Leading underscores

A leading underscore doesn't mark a name as private API; `__all__` does.
Name modules, module-level classes, functions and constants, and methods without one.

Keep a leading underscore only on something that other code must not modify or call:

* internal state, such as `self._opkg_helper` or a cache;
* methods that are internal logic or partial helpers of their class, such as `AIDEConfig._baseline_is_valid()`, one of the checks that `verify()` makes, or `OpkgHelper._run()`, which bypasses dry run and the list of installed packages.
  Other modules must not call them; tests may.

Don't name a module after a standard library module: `logging.py` would shadow the standard one whenever the package directory is on `sys.path`.
That is why the logging helpers are in `log.py`.


## Formatting and linting

The code follows NI's [Python styleguide](https://github.com/ni/python-styleguide), which runs flake8 (with docstring, import order and naming plugins), black and isort.
[pyproject.toml](../../pyproject.toml) pins it to one commit, in the `lint` dependency group.

* Install it with `pip install --group lint`, which needs pip 25.1 or later; see [CONTRIBUTING.md](../../CONTRIBUTING.md).
  Use Python 3.12 or later: some of the tests use syntax that older versions can't parse.
* `make lint` checks every Python file in `src/` and `tests/`, and CI runs it on every pull request.
  `make format` reformats the files that have findings, with black and isort; fix the rest by hand.
  Pass `NPS=<path>` to use a styleguide that isn't on `PATH`.
* Indent with 4 spaces, never tabs, and keep lines to 100 columns.
  [.editorconfig](../../.editorconfig) sets this up for editors.
* Give every module a docstring, and every public class, function and method one in the Google style.
  In `test_*.py` files, the module and its test functions don't need one.
* Fix the code rather than silence a finding.
  Add a `# noqa: <code>` only where the rule is wrong for that line, with a comment that says why.
* To move to a newer styleguide, change the pinned commit and fix its new findings in the same pull request.
