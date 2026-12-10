# Extensions: Optional Capabilities

Extensions can be enabled per project and are not part of the stable protocol required by every repository. Each extension's README documents its capability boundaries and current compatibility sources to prevent optional logic from leaking back into `core/`.

## Extension List

- `patrol/`: Fully pluggable periodic patrol & anti-degradation self-upgrade engine (supports manual, `github-actions`, `local-launchd`, `git-hook`)
- `ui-parity/`: Frontend visual, styling, 3D LookDev, and i18n dual-track parity suite (distilled from WebULab)
- `web-handoff/`: Token-saving web LLM handoff packaging and one-click whitelist write-back suite (distilled from WebULab)
- `sdlc-trace/`, `evolution/`, `benchmarks/`, `metrics/`, `review-orchestration/`: Existing optional AI-SDLC extensions
