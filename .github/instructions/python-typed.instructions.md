---
description: "Use when writing, reviewing, or refactoring Python code. Enforces strict typing, type annotations, error handling, data models, async patterns, testing, security, and immutability best practices."
name: "Python Code Standards"
applyTo: "**/*.py"
---
# Python Code Standards

## General Principles
- Write typed Python. Every function parameter and return value must have a type annotation.
- Prefer explicit types over `Any`. Use `Any` only as a last resort and document why.
- Use modern syntax: `list[int]`, `dict[str, float]`, `str | None` instead of `Optional`, `tuple[int, ...]`.

## Type Annotations
- Annotate all function arguments and return types.
- Annotate class attributes (instance and class variables).
- Annotate module-level constants and variables.
- Use `typing.Protocol` for structural subtyping when duck typing is intended.
- Use `typing.TypeVar` and `typing.Generic` for reusable generic components.
- Use `typing.overload` when a function has multiple distinct signatures.

## Imports
- Import types from the `typing` module or `collections.abc` as needed.
- Prefer `from typing import ...` for heavily used types to keep signatures readable.

## Type Checking
- Run a static type checker (e.g., `mypy`, `pyright`, or `basedpyright`) in strict mode in CI.
- Treat type-checker errors as blocking.
- Do not use `# type: ignore` without a comment explaining the exception.

## Error Handling
- Define a project-level exception hierarchy rooted in a custom base exception.
- Raise specific exception types — never raise bare `Exception` or use bare `except:`.
- Always catch the narrowest exception type possible.
- Prefer `try / except / else / finally` structure; put the happy path in `else`.
- Re-raise with `raise` (not `raise e`) to preserve the original traceback.
- Use `ExceptionGroup` / `except*` when aggregating multiple failures.

## Data Models
- Use `@dataclass` for mutable value objects with clear field definitions.
- Use `@dataclass(frozen=True)` or `NamedTuple` for immutable value objects.
- Use `typing.TypedDict` for dictionaries with a known schema when a dataclass is overkill.
- Prefer dataclasses over raw `dict[str, Any]` for structured data — they provide type safety, default values, and readability.
- Use `__post_init__` for validation logic in dataclasses rather than `__init__`.

## Immutability
- Use `frozenset` instead of `set` for constant collections.
- Use `tuple` instead of `list` for sequences that should not grow or shrink.
- Mark module-level constants with `Final` and use `UPPER_SNAKE_CASE`.
- Use `@property` for computed or derived values instead of storing redundant state.

## Async
- Use `async def` for I/O-bound operations (network, file, database calls).
- Never call blocking I/O (e.g., `requests.get`, `time.sleep`) inside an async context — use `asyncio` equivalents or `asyncio.to_thread`.
- Use `asyncio.TaskGroup` for structured concurrency instead of manual `create_task`.
- Prefer `async with` for resources that need cleanup (connections, locks).
- Annotate async functions with `async def ... -> Awaitable[T]` only when the coroutine is not directly awaited; otherwise use the direct return type.

## Testing
- Use `pytest` as the test framework.
- Name test files `test_<module>.py` and test functions `test_<behavior>`.
- Use `@pytest.fixture` for shared setup; prefer fixture scope minimization.
- Test edge cases and error paths, not just the happy path.
- Use `@pytest.mark.parametrize` for data-driven tests instead of looping over inputs.
- Keep tests independent — no ordering dependencies between test cases.

## Security
- Never hardcode secrets, API keys, or passwords in source code — use environment variables or a secrets manager.
- Validate and sanitize all external input at the boundary (API endpoints, CLI args, file parsers).
- Never use `eval()`, `exec()`, or `__import__()` on untrusted input.
- Use parameterized queries for database access — never format SQL with f-strings.
- Prefer `pathlib.Path.resolve()` and check paths stay within expected directories to prevent path traversal.

## Code Style
- Follow PEP 8.
- Use descriptive variable and function names.
- Keep functions small and focused.
- Document complex logic with inline comments, not just docstrings.

## Examples

### Good
```python
from typing import Protocol

class Drawable(Protocol):
    def draw(self, canvas: Canvas) -> None: ...

def render(items: list[Drawable], scale: float = 1.0) -> Image:
    ...

# Data model
@dataclass(frozen=True)
class User:
    id: int
    name: str
    email: str | None = None

# Error handling
class AppError(Exception):
    """Base exception for the application."""

class NotFoundError(AppError):
    pass

try:
    result = fetch_user(user_id)
except NotFoundError:
    logger.warning("User not found: %s", user_id)
    result = None
```

### Bad
```python
def render(items, scale=1.0):  # missing types
    ...

user = {"id": 1, "name": "Alice"}  # unstructured dict — use a dataclass

try:
    result = fetch_user(user_id)
except:  # bare except — catches KeyboardInterrupt, SystemExit, etc.
    pass
```
