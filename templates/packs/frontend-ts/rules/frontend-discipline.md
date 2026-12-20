---
scope: on_demand
description: "Activate when editing TypeScript, React, or Vite UI modules, styles, state, or routing: enforces style isolation, strict typecheck/build, and real browser checks."
globs: ["src/**/*.ts", "src/**/*.tsx", "src/**/*.css"]
tier: evolvable
---

# Frontend TypeScript / Vite Engineering Discipline

1. **Scope styles and routes cleanly**: Prefix page/component-specific styles and keyframes so global resets never bleed across views; register routes modularly instead of bloating entry files.
2. **Require green typecheck and production build**: Run typecheck and build (e.g., `tsc -b` + `vite build` / `pnpm build`) before completion. Never mask type errors with `as any` or `@ts-ignore`.
3. **Verify interactive UI in a real browser**: For UI, canvas, or state-flow changes, verify key states, zero console errors, and responsive layouts in a real browser rather than guessing from static code.
