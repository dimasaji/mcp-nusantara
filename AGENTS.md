## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).

## Nusantara development workflow

For Nusantara bug fixes, features, or refactoring, follow [the development workflow](docs/NUSANTARA_DEVELOPMENT_WORKFLOW.md): Graphify -> Diagnosing Bugs -> TDD -> Codebase Design -> Code Review. Read each installed skill when its stage applies; record evidence or a justified skip for every stage.

## Development and promotion

- Continue V1 implementation and integration testing in `mcp-nusantara`, starting from `codex/restructure-20261124`. Use a work branch for changes.
- Treat `dimasaji/nusantara-llm` as the curated stable repository. Promote only the relevant, reviewed changes after they pass verification in this repository. Keep test outputs, temporary files, credentials, and runtime data out of the promotion.
- For changes to SOP chat, verify DAFDUK-01 from the browser with approved SOP evidence and an active local provider. Record the source commit, test results, SOP version, and citation pages in the promotion PR.
- For work on V1 backend chat and Hermes, follow [NUS-V1-HERMES-BACKEND-INTEGRATION-001](docs/contracts/NUS-V1-HERMES-BACKEND-INTEGRATION-001.md).
