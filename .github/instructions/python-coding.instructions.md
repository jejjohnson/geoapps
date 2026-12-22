---
applyTo: "packages/**/*.py,tests/**/*.py,scripts/**/*.py"
---

# Python Coding Standards

The house style is the maintainer's `python-style` skill; `.claude/rules/code.md` ("House style") carries its essentials and geoapps' one documented departure from it. This file is the short form for Copilot.

## Modern Python (3.12+)

- Type hints on **all** public functions, methods, and module-level variables
- Modern union syntax: `X | None` not `Optional[X]`, `X | Y` not `Union[X, Y]`
- Built-in generics: `list[int]`, `dict[str, Any]` not `List[int]`, `Dict[str, Any]`
- `pathlib.Path` over `os.path`
- f-strings for string formatting
- `dataclasses` for plain data containers; Pydantic models for anything validated at a boundary (step parameters, event-kind marks, API schemas)
- `Enum` for fixed sets of constants
- Context managers (`with` statements) for resource handling
- Specific exception types (never bare `except:`)
- Proper exception chaining (`raise ... from ...`)
- Early returns / guard clauses to reduce nesting

## Package Preferences

| Purpose | Preferred Package |
|---------|-------------------|
| Logging and script output | `loguru` (never stdlib `logging` or progress `print`s) |
| CLI and script arguments | `cyclopts` (never argparse, click or typer) |
| Data containers | `dataclasses` (stdlib); Pydantic at boundaries |
| Database access | SQLAlchemy 2 + GeoAlchemy2, through `geoapps_db.repo` only |
| Configuration | `geoapps.toml`, read by `geoapps_core.config` |
| Path handling | `pathlib` (stdlib) |
| HTTP | `httpx` |
| Testing | `pytest` |

## Comments and naming

- Shape and equation comments sit to the right of array code (`t = np.asarray(t_det)  # (K,)`), geoapps' one departure from `python-style`; other comments go above the line and say *why*, not *what*
- Equations are Unicode, in the `eman-style-math` notation (`# π_d = p_d · v_d · g(Q̂_d)`)
- Descriptive names (`posterior_precision`, not `Lam`); the symbol lives only in the equation comment
- One operation per line; step headers (`# --- whiten ---`) split a long function into stages

## Documentation

- Module-level docstrings explaining purpose and naming the workstream or gate the module serves
- Function/method docstrings for all public APIs (Google style)
- Docstrings open with a one-line summary and the defining equation in Unicode (`σ² = ∑ᵢ (xᵢ − μ)² / N`), never `$…$`; a function that implements a method adds a numbered `Algorithm:` section; `Args:` give each name's meaning and symbol, without the type
- Tests are named after the design plan's gates (`test_e4_…`) when they protect one
