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
Name modules, and module-level classes, functions and constants, without one.

Keep a leading underscore only on something that other code must not modify or bypass:

* internal state, such as `self._opkg_helper` or a cache;
* methods internal to their class, such as `AIDEConfig._baseline_is_valid()`, since `__all__` can't declare a class's members.

Don't name a module after a standard library module: `logging.py` would shadow the standard one whenever the package directory is on `sys.path`.
That is why the logging helpers are in `log.py`.
