---
inclusion: always
---

# Implementation Discipline & Execution Traceability

## 1. Core Execution Principles

- Follow the user's prompt precisely.
- Implement only what has been requested.
- Do not introduce unnecessary abstractions, design patterns, layers, or complexity.
- Prefer the simplest maintainable implementation.
- Follow the existing project architecture and coding conventions.
- Reuse existing utilities, functions, components, and services wherever possible.
- Do not duplicate existing functionality.
- Do not perform unrelated refactoring or modifications.
- Do not silently change existing behavior.

## 2. Understand Before Implementing

Before making changes:

1. Understand the exact requirement.
2. Inspect relevant existing files and their dependencies.
3. Identify where the requested functionality belongs.
4. Understand the existing implementation before modifying it.
5. Identify the minimum files and changes required.

Do not make assumptions about architecture or business logic.

If a requirement is ambiguous and materially affects implementation, ask for clarification.

## 3. Follow Prompt Sequence

- Treat the user's prompt as the implementation specification.
- Identify the individual requirements and their order.
- Implement them in the same logical sequence as requested.
- Maintain a clear mapping between each requirement and its implementation.
- Do not skip requirements.
- Do not combine unrelated requirements into unnecessarily complex implementations.
- If implementation order must differ due to dependencies, explain why in the final report.

## 4. Implementation Constraints

- Write clean, modular, readable code.
- Avoid overengineering.
- Avoid unnecessary helper classes, services, interfaces, and abstractions.
- Keep functions focused and reasonably small.
- Maintain separation of concerns without introducing excessive layers.
- Use deterministic logic wherever possible.
- Handle errors and edge cases appropriately.
- Do not add dependencies unless necessary.
- Do not create additional documentation or files unless required.

## 5. Scope Control

- Modify only files necessary to fulfill the request.
- Preserve existing working functionality.
- Do not rewrite entire files when localized modifications are sufficient.
- Do not modify unrelated configurations.
- Never remove existing functionality without explicit justification.
- If an architectural change is genuinely necessary, explain its necessity.

## 6. Mandatory Post-Implementation Execution Report

After EVERY implementation prompt, provide a structured report directly in the chat.

The report is mandatory, regardless of how small the implementation is.

### Implementation Sequence

Provide a table with the following columns:

| Sequence | Section / Part | Purpose | File(s) |
|---|---|---|---|

Rules:

- Follow the actual logical execution sequence.
- Align the sequence with the requirements in the user's original prompt.
- Describe each meaningful implementation part separately.
- Explain what was implemented and why.
- Mention the exact file path(s) where the implementation was written.
- Do not group unrelated implementations into one row.
- Include backend, frontend, database, configuration, and test files wherever applicable.
- If multiple functions or components were implemented in one file, identify their names in the Section / Part column.
- If one requirement affects multiple files, list the relevant files in the same row.
- Do not report planned changes as completed changes.
- Report actual modifications, not assumptions.

### Additional Summary

After the implementation table, provide:

1. **Files Modified:** List all modified and newly created files.
2. **Validation:** Tests, builds, or checks actually executed and their results.
3. **Unimplemented Items:** Explicitly mention anything requested but not implemented, with reasons.
4. **Complexity Notes:** Mention any significant architectural decisions, abstractions, or non-obvious logic introduced.

If no tests were executed, explicitly state that.

## 7. Accuracy and Transparency

- Never claim that an implementation is complete unless it is actually complete.
- Never claim that tests passed unless they were executed successfully.
- Clearly disclose assumptions, limitations, and incomplete work.
- Do not hide additional changes.
- Keep the final report concise but sufficiently detailed to allow the user to understand the implementation without reading every source file.

## 8. Final Priority

Correctness, simplicity, traceability, and adherence to the user's requirements take priority over implementation sophistication.

The objective is not to write the most sophisticated code.

The objective is to deliver the requested functionality with the minimum necessary complexity and maximum implementation clarity.