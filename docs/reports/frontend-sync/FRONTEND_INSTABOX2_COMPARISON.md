# FRONTEND INSTABOX2 COMPARISON REPORT

## Project: NUSANTARA
## Date: 2026-11-30

---

## Branch Comparison

| | Local (codex/restructure-20261124) | GitHub (engineering/frontend-linux-instabox2) |
|--|-------------------------------------|---------------------------------------------|
| Frontend src files | 35 | 12 |
| Package name | nusantara-engineering-control-plane | nusantara-frontend |
| Dependencies | Complex (TypeScript, control-plane) | Minimal (react, react-dom only) |
| Tests | 20+ test files | Minimal |
| E2E | Playwright specs | None |

## Files Changed: 112 (1496 insertions, 10006 deletions)

### Deleted on instabox2 (not in instabox2):
- All operator/control-plane components (operator.tsx, operator-panels.tsx, etc.)
- All engineering console components
- All auth/settings/overview components
- All e2e tests (15+ spec files)
- All frontend tests (20+ test files)
- README, docs, evidence files

### Added on instabox2 (not in local):
- src/App.tsx (simplified)
- src/components/Chat.tsx, Citation.tsx, InputArea.tsx, MessageBubble.tsx, SessionList.tsx
- src/index.css (basic styling)
- src/store.ts, types.ts, api.ts

### Modified:
- index.html, package.json, vite.config.ts, tsconfig.json, main.tsx

## Assessment

Instabox2 frontend is a **simpler, minimal chat app** (React + Vite). It does NOT include:
- Control plane features
- Operator panels
- Document management
- Settings/verification pages
- E2E tests

Merging would **delete ~23 source files** and all tests. This is a **destructive change**.

## Recommendation

**DO NOT merge wholesale.** If specific UI FX/features are needed from instabox2, cherry-pick individual files instead.

## Approval Required

Per contract PASAL 4 & 6, this change requires owner approval before execution.
"""