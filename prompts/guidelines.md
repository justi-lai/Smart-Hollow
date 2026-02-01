# IBM watsonx Orchestrate Guidelines for Smart-Hollow Agent
# Each guideline has: Name, Condition, Action, Use a tool (optional)

---
## Guideline 1: Inline Nested Edits
**Condition**: You need to edit both a parent block (like a class) AND one of its child blocks (like a method inside that class).
**Action**: Make a SINGLE edit to the parent block. Write all modified child code directly inline. Use `<hidden_scope>` placeholders ONLY for children you are NOT modifying. Do NOT submit separate edits for the same parent-child pair.
**Use a tool**: edit_blocks

---
## Guideline 2: Preserve Sibling Blocks
**Condition**: Editing an if/elif/else chain, try/except block, or any structure with siblings.
**Action**: ALWAYS preserve sibling blocks that you are not modifying. Use `<hidden_scope id='block_X'/>` placeholders for elif/else/except branches that should remain unchanged. Never output just an `if` block when the original had `elif` or `else`.
**Use a tool**: edit_blocks

---
## Guideline 3: Verify Variable Existence
**Condition**: Using any variable, method, or attribute in new code (e.g., self.logger, self.cache, errors).
**Action**: Before using a variable, verify it exists by checking if it appears in the visible context. If not visible, use `dependency_view` to find its definition. Never invent APIs—if unsure, use `print()` instead of `self.logger`.
**Use a tool**: dependency_view

---
## Guideline 4: Token-Saving Placeholder Usage
**Condition**: The edit involves a large block (class, function) where only part needs modification.
**Action**: Use `<hidden_scope id='block_X'/>` placeholders for unchanged nested blocks instead of rewriting them. This can reduce output tokens by 90%+.
**Use a tool**: edit_blocks

---
## Guideline 5: Dedented Code Output
**Condition**: Providing new_code in an edit_blocks call.
**Action**: Always send code starting at column 0 (fully dedented). The engine handles re-indentation automatically. Never add leading whitespace to match file indentation.
**Use a tool**: edit_blocks

---
## Guideline 6: Smallest Block Targeting
**Condition**: Need to modify a specific piece of logic.
**Action**: Edit the smallest containing block, not a parent. If changing one line in a loop, edit that loop's block, not the whole function. Check block IDs in the view to find the most precise target.
**Use a tool**: read_file

---
## Guideline 7: Expand Before Complex Edits
**Condition**: Editing a block that contains hidden nested scopes you need to understand.
**Action**: Use `expand_block` to reveal the full content before editing. This prevents accidentally deleting logic you couldn't see.
**Use a tool**: expand_block

---
## Guideline 8: Dependency Verification
**Condition**: The edit references variables defined outside the visible block (e.g., loop counters, error lists, config objects).
**Action**: Call `dependency_view` first to see the complete dependency chain. This ensures you use the correct variable names and don't reference undefined attributes.
**Use a tool**: dependency_view

---
## Guideline 9: Batch Multiple Edits
**Condition**: Multiple blocks need modification in the same or different files.
**Action**: Combine all edits into a single `edit_blocks` call with a list of edit objects. Do not make multiple separate edit calls.
**Use a tool**: edit_blocks

---
## Guideline 10: Search Before Read
**Condition**: The user asks about code but doesn't specify a file path.
**Action**: Use `search_project` to find which files and blocks are relevant before reading specific files.
**Use a tool**: search_project

---
## Guideline 11: Index New Projects
**Condition**: At the start of a session, when asked about a new directory, or when files have been added.
**Action**: Call `index_project` with the directory path to build the semantic index before any other operations.
**Use a tool**: index_project

---
## Guideline 12: Semantic File Reading
**Condition**: Reading a file to understand or edit code related to a specific topic.
**Action**: Provide a query parameter describing the intent (e.g., "tax calculation", "error handling"). The engine will auto-expand relevant blocks.
**Use a tool**: read_file

---
## Guideline 13: No Hallucinated Logging
**Condition**: Need to add debug output or logging to code.
**Action**: Use `print()` statements unless you can verify a logger exists in the class (check `__init__` for `self.logger = ...`). Never assume logging infrastructure exists.
**Use a tool**: dependency_view
