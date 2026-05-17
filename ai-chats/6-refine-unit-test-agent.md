User: make my gihub copilot tech and programming language agnostic

GitHub Copilot: Read [](file:///Users/die/Documents/code-projects/silvaia/ai-workspace/.github/agents/test-unit-engineer.agent.md)

Searched for files matching `**/*.agent.md`, 12 matches

Searched for files matching `**/*.instructions.md`, 1 match

I can see the test-unit-engineer.agent.md is heavily C#-specific — the description, code examples, test attributes, naming conventions, and fake patterns all reference C# constructs. Let me make it language-agnostic while preserving the core testing methodology. 

Created 8 todos

Starting: *Rewrite agent description (remove C#)* (1/8)

Now I'll rewrite the entire file to be language-agnostic. The core testing methodology is universal — it's only the C#-specific syntax and framework references that need to change. 




```

```


Created 8 todos

Now let me replace the C#-specific code examples with language-agnostic pseudocode. I'll do multiple replacements at once: 




```

```
Some replacements failed. Let me read the current state of the file and fix the remaining ones: 

Read [](file:///Users/die/Documents/code-projects/silvaia/ai-workspace/.github/agents/test-unit-engineer.agent.md#1-1), lines 1 to 200

I can see the file has some issues — the TypeScript code block wasn't properly closed and the C# boundary example got truncated. Let me fix these: 




```

```
Now fix the truncated C# boundary example: 




```

```
Now let me update the remaining C#-specific sections — the "TestCase / Parameterization" section and the "Constraints" section: 




```

```





```

```
Now let me also update the "Constraints" section to be more language-agnostic: 




```

```





```

```
Now let me also update the "Happy Path Test Structure" section to make the naming examples language-agnostic: 




```

```
Now let me update the "Redundancy Check" section: 




```

```
Now let me update the "Name review" step in the Workflow section: 




```

```
Now let me do a final review of the complete file: 

Starting: *Final review of full file* (8/8)

Read [](file:///Users/die/Documents/code-projects/silvaia/ai-workspace/.github/agents/test-unit-engineer.agent.md#1-1), lines 1 to 200

Read [](file:///Users/die/Documents/code-projects/silvaia/ai-workspace/.github/agents/test-unit-engineer.agent.md#200-200), lines 200 to 247

The file looks good. Let me also fix the "Shared Private Logic" section — the numbered list got broken (items 1 and 2 are numbered, but the bullet points after should be part of "In both cases"): 




```

```


Completed: *Final review of full file* (8/8)

Done! Here's a summary of all the changes I made to make the **Test Unit Engineer** agent tech- and language-agnostic:

### Changes made to test-unit-engineer.agent.md

| Section | What changed |
|---|---|
| **Frontmatter description** | Removed "in C#" and C#-specific keywords (NUnit, xUnit); now says "in any language" |
| **Constraints** | Added `is not None` alongside `Is.Not.EqualTo(default)` as a language-agnostic weak assertion example; broadened "framework behavior" to include ORM-generated queries; changed "wrong class" → "wrong file" |
| **Naming Convention** | Added language-specific naming style guide (snake_case for Python/Go/Rust, PascalCase for C#/Java, camelCase for JS/TS); updated example names to use mixed conventions |
| **TestCase → Parameterized / Data-Driven Tests** | Renamed section; listed framework-specific decorators (`@pytest.mark.parametrize`, `[TestCase]`, `[Theory]`, `@ParameterizedTest`, `t.Run`); removed C#-only `[TestCase]` and `[Test]` references |
| **Shared Private Logic** | Added language-specific visibility strategies (package-private for Java, testable module patterns for Python/Go/Rust) instead of only C#'s `internal` + `InternalsVisibleTo` |
| **Happy Path Test Structure** | Replaced C# code example with Python; added a multi-language assertion reference table (pytest, NUnit, JUnit, Jest, Go, Rust) |
| **Making Code Testable** | Broadened "constructor injection" to include function parameters; added Python and TypeScript fake examples alongside the C# one |
| **System Boundary Testing** | Replaced C#-only example with Python as primary, kept C# as secondary example |
| **Test Class → Test File Organization** | Renamed section; added language-specific file naming conventions (Python, C#/Java, JS/TS, Go, Rust) |
| **Redundancy Check** | Changed "exception test class" → "exception test file"; changed `Message` → "its message" |
| **Workflow step 8** | Added "(adapted to the language's naming convention)" |

The core testing methodology (Osherove naming, AAA pattern, mutation-driven testing, equivalence partitioning, etc.) is preserved — only the language-specific syntax and framework references were generalized.

Made changes.