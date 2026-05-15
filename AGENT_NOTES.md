# Agent Notes

## How To Work In This App

Read these first:
- [HANDOVER.md](/Users/solmaz/relationship_app/HANDOVER.md)
- [index.html](/Users/solmaz/relationship_app/index.html)
- [app.py](/Users/solmaz/relationship_app/app.py)

## Coding Rules

### 1. Check existing code first
- Do not add a new pattern before checking whether the app already has one.
- Reuse the current shared helpers, render flow, and CRUD structure.
- Search the existing file before adding helpers, state, routes, or markup patterns.

### 2. No duplicate code
- Do not copy the same render block, action block, or state logic across sections if it can be shared.
- If the same HTML or JS pattern appears more than once, extract a helper instead of repeating it.
- Prefer one shared implementation over section-specific hacks.

### 3. No spaghetti code
- Do not layer quick fixes on top of unclear logic.
- Do not create multiple competing flows for the same feature.
- Do not add a second architecture just to solve one local problem.
- Keep one clear path for:
  - data loading
  - form submission
  - edit
  - delete
  - rendering

### 4. Optimize for long-term maintainability
- Choose the version that will still make sense in a few months.
- Prefer boring, clear, durable code over clever code.
- If a faster fix creates future confusion, do the cleaner fix instead.
- Before changing behavior, ask: is this the best long-term shape or just the fastest patch?

### 5. Preserve the current design system
- Follow the app's current visual language.
- Extend existing CSS classes and helpers before adding one-off inline styles.
- If repeated inline styling appears, consolidate it into reusable classes or helpers.

### 6. Keep backend and frontend aligned
- If a route or data contract changes, verify both sides.
- Do not leave dead frontend code pointing to old API behavior.
- Do not introduce route mismatches or duplicated request paths.

### 7. Prefer shared helpers
- Use or extend existing helpers for:
  - note card metadata/actions
  - dashboard state syncing
  - feed rendering
  - delete/update flows
- If adding a new helper, keep it generic enough for reuse.

### 8. Verify before claiming done
- Check the current served code, not just the edited file.
- For backend edits, run:

```bash
python3 -m py_compile /Users/solmaz/relationship_app/app.py
```

- For frontend script validity, run:

```bash
node -e "new Function(require('fs').readFileSync('/Users/solmaz/relationship_app/index.html','utf8').match(/<script>([\s\S]*)<\/script>/)[1])"
```

- If behavior is browser-related, check:
  - console errors
  - network requests
  - whether the served page contains the expected code

### 9. Do not guess when runtime evidence is available
- If something hangs, inspect the browser console and network.
- If a request never reaches the server, do not keep patching backend code blindly.
- If a server route works in isolation, inspect the browser/runtime path next.

### 10. Keep user-facing behavior simple
- The app should feel calm, clean, and mobile-friendly.
- Avoid overbuilding.
- Add features in a way that keeps the app understandable for two people using it regularly.

## Default Approach For Changes

1. Read existing implementation.
2. Identify whether a shared pattern already exists.
3. Extend that pattern instead of creating a parallel one.
4. Make the smallest clean change that solves the real problem.
5. Verify the real runtime behavior.

## Anti-Patterns To Avoid

- adding one-off section-specific delete/edit flows
- duplicating feed card markup across many sections without helpers
- fixing browser/runtime bugs with backend-only guesses
- introducing state that mirrors existing state without need
- leaving debug code or temporary workaround code in place
- changing UX structure without checking mobile impact
