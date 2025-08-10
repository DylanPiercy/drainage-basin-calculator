# Commit Message Conventions

To keep commit history clean, meaningful, and consistent, commit messages follow this convention.

---

## Format

`type <scope>: message`

- `type`: Describes the kind of change being made.
- `scope` (optional): Describes the area of the codebase affected.
- `message`: A brief summary of the change.

---

## Commit Types

| Type       | Description                                                                 |
|------------|-----------------------------------------------------------------------------|
| `build`    | Changes that affect the **build** or external dependencies.                 |
| `docs`     | Changes to **documentation** and **comments**.                              |
| `feat`     | Introduces or changes a **feature** of the project.                         |
| `fix`      | Fixes a **bug** or unintended behavior.                                     |
| `git`      | Changes to **Git settings**.                                                |
| `merge`    | Merge of git branches.                                                      |
| `perf`     | Improves **performance** of the codebase.                                   |
| `refactor` | **Code restructuring** without changing behavior or adding features.        |
| `revert`   | Reverts a previous commit.                                                  |
| `style`    | Changes that **don’t affect logic**, like formatting or spacing.            |
| `struct`   | Changes to **project structure** (e.g., file reorganisation).               |
| `test`     | Adds or updates codebase **tests**.                                         |
| `temp`     | A **temporary** change to the code.                                         |

---
