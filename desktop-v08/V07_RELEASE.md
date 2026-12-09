# DOC CREATORS AI V0.7

2026-12-09. Cumulative V0.6 archive plus multi_review.py, app_v07.py and new tests. Start with `python app_v07.py` after installing requirements.txt. New workspace ~/.doc-creators-v07; no automatic migration. Use synthetic/public records only.

Regression: 257 tests; new: 32 tests; total 289 passed. One Linux Xvfb GUI smoke test produced actual DOCX and XLSX with mocked confirmation dialogs. No actual LLM, Mac ARM64 or security certification. New multi-source tab uses editable JSON; relationships and semantic interpretation require human review. Legacy workflows are not universally gated. Cross-template dependency graph is not implemented.

GitHub dev/v07 commit 86a72abfe8f05c4637ff07b7c12fb69ee62e5b42 contains the two new Python modules, matching local Git blob hashes. Full cumulative archive and tests are delivered separately. No main branch merge.
