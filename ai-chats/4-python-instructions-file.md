User: /create-instructions add an instructions file that contains best practices when writing python code since our codebase is a python codebase. Specially the type checking part, we want typed python. Dont assume what structure we use or what kidn of app it is, just know we use python

GitHub Copilot: Optimized tool selection

Read skill [create-instructions](file:///Users/die/.vscode/extensions/github.copilot-chat-0.48.1/assets/prompts/skills/create-instructions/SKILL.md?vscodeLinkType%3Dskill)

Read skill [agent-customization](file:///Users/die/.vscode/extensions/github.copilot-chat-0.48.1/assets/prompts/skills/agent-customization/SKILL.md?vscodeLinkType%3Dskill)

Read skill `agent-customization`: [](file:///Users/die/.vscode/extensions/github.copilot-chat-0.48.1/assets/prompts/skills/agent-customization/references/instructions.md)

Created [](file:///Users/die/Documents/code-projects/fence/.github/instructions)

Created [](file:///Users/die/Documents/code-projects/fence/.github/instructions/python-typed.instructions.md)

I've created python-typed.instructions.md in the `fence` workspace. Here's what it enforces:

- **Strict typing**: All function parameters, return values, class attributes, and module-level variables must be annotated.
- **Modern syntax**: `list[int]`, `str | None`, `tuple[int, ...]` instead of legacy `Optional`, `List`, etc.
- **No `Any` without justification**: Explicit types preferred; `Any` only as a last resort with documentation.
- **Structural subtyping**: Use `typing.Protocol` for duck typing.
- **Generics & overloads**: Use `TypeVar`, `Generic`, and `overload` where appropriate.
- **CI blocking**: Static type checking in strict mode; `# type: ignore` requires an explanatory comment.

### Example prompts to see it in action
- "Add a new endpoint to `main.py` that accepts a list of user IDs and returns a summary dict."
- "Refactor the helper in `lib/` to use a `Protocol` instead of concrete classes."
- "Review `main.py` for missing type annotations and fix them."

### Related customizations to consider next
- **Testing instructions** (`.github/instructions/python-testing.instructions.md`): Enforce `pytest`, fixture patterns, and coverage thresholds.
- **API design instructions** (`.github/instructions/api-design.instructions.md`): Rules for route naming, request/response schemas, and OpenAPI alignment.
- **Project-specific agent** (`.github/agents/python-engineer.agent.md`): A custom agent with tool restrictions focused on Python and type-checking workflows.

Would you like me to create any of these next, or adjust the current instruction?

Made changes.

User: the instructions are mostly about typed python, but are we missing nay other good instructions we should use?

GitHub Copilot: Good question! The current file is heavily focused on typing. Here are other universally applicable Python best practices that are missing:

| Category | What's Missing |
|---|---|
| **Docstrings** | Convention (Google/NumPy style), when to write them, what to include |
| **Error handling** | Custom exception hierarchies, avoid bare `except`, prefer specific exceptions |
| **Data models** | `dataclass` / `NamedTuple` for structured data vs raw dicts |
| **Immutability** | `frozenset`, `tuple` over `list` for constants, `@property` for computed values |
| **Async** | When to use `async`/`await`, avoiding blocking calls in async contexts |
| **Logging** | Use `logging` module over `print()`, structured logging |
| **Testing** | `pytest` conventions, test naming, fixture patterns |
| **Security** | No hardcoded secrets, input validation, avoid `eval`/`exec` |
| **Performance** | Generator expressions for large datasets, avoid premature optimization | 

Analyzing your answers...




```

```





```

```





```

```
The file has been expanded with six new sections. Here's what was added:

| Section | Key Rules |
|---|---|
| **Error Handling** | Custom exception hierarchy, no bare `except`, narrowest catch, `raise` not `raise e`, `ExceptionGroup` for multiple failures |
| **Data Models** | `@dataclass` for mutable, `@dataclass(frozen=True)` / `NamedTuple` for immutable, `TypedDict` for lightweight schemas, no raw `dict[str, Any]` |
| **Immutability** | `frozenset`/`tuple` for constants, `Final` + `UPPER_SNAKE_CASE`, `@property` for computed values |
| **Async** | `async def` for I/O, no blocking calls in async context, `TaskGroup` for concurrency, `async with` for resources |
| **Testing** | `pytest`, `test_<module>` naming, fixtures with minimal scope, `@pytest.mark.parametrize`, independent tests |
| **Security** | No hardcoded secrets, validate input at boundaries, no `eval`/`exec`, parameterized queries, path traversal prevention |

The examples section was also updated to show dataclass and error handling patterns alongside the typing examples.

The file was renamed from "Python Typed Code Standards" to **"Python Code Standards"** in the frontmatter, and the description was broadened so the agent discovers it for all Python-related tasks — not just typing.

Made changes.