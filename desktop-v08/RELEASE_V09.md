# DOC CREATORS AI V0.9 - register linking

Experimental cumulative V0.8 upgrade, synthetic/public data only. New workspace defaults to `~/.doc-creators-v09`. Do not use older app builds against a V0.9 workspace. The updated core refuses derived register sources unless the V0.9 register-aware workspace is active. Historical exports remain immutable.

## Start

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app_v09.py
```

Use `--workspace /path/to/private-workspace` to open a compatible **copy** of a previous private workspace; retain its backup. V0.9 uses the existing versioned SQLite tables and introduces register/register_row record kinds. No destructive migration. macOS ARM64 build script: `bash build_macos_v09.sh` (requires locally installed PyInstaller and dependencies; actual target build not tested). No model weights bundled.

## New tab 12: registers and linking

- Select a generic example or learn a proposed schema from a reviewed Skill Factory template. Six examples in `register_examples_v09.json`: incoming, outgoing, tasks, intake, forms, educational sessions. They are illustrative, not prescribed official forms. Confirm semantic equivalence, metric meaning and actual data fields. Same label or numeric field is not proof it should be summed. Learning from a template proposes a count metric and optional numeric sums, not automatic application.
- Register schema: title, typed fields, metric list. Review then save. Existing records prevent incompatible field schema edits; create a new register and explicitly migrate after review. Metric edits create a new version and invalidate earlier summaries. Text status values match literally; examples use `done` and `pending`, not official status codes.
- Each row has stable record ID (unique per register), explicit scope and event date, reviewed data and reason, version and provenance. No overwrite: corrections create new versions. Void preserves history; a voided key cannot be reused. Manual entry is explicitly reviewer-confirmed, not independently verified. Edit form or JSON. The simple GUI form is best for small schemas; large schemas can use JSON or XLSX.
- Import XLSX (one row per record, row 1 headers). Required metadata headers `record_id`, `scope`, `event_date`; other headers match field ID or label, or explicit JSON mapping. Preview and review all rows; import is one SQLite transaction. Reject duplicate IDs, duplicate/ambiguous headers, formula/error cells and invalid values. Source workbook hash, sheet, row and mapping retained. Existing keys must be corrected individually rather than overwritten in bulk. XLSX imported source files are preserved locally. DOCX/PDF table-to-register extraction is not automatic in this version.
- Record from bundle: tab 10 must already contain reviewed bundle data; enter record metadata and review the mapping `register_field -> shared_key` or `register_field -> D1.field` (including computed outputs). Store originating graph pin, source pins, selected mapping, input provenance and prepared digest. Changes to origin graph or source require new review. A bundle that consumes a derived register summary cannot feed any register, to prevent circular counting. Changing a live unsaved matrix answer does not retroactively change an approved historical record; use an explicit correction.
- Period calculation: exact scope, inclusive event dates, end <= as-of. Supported metrics count, sum, count_equals. Missing metric values are not zero. Empty periods need an explicit confirmation. A late record in the period invalidates old reports; the as-of is the reporting cutoff, not a full bitemporal database reconstruction. Scope is an exact user-defined code, not an inferred organizational hierarchy. Cross-register joins are not yet supported.
- Export a new XLSX with Summary, Register, Trace. Summary values are exact text; detail numbers are numeric when safe under Excel precision, otherwise text. Trace contains source/pin and exact data. Existing exports are never overwritten.
- Publish a reviewed period summary into the current case as a generated fact source. Each metric becomes an exact-label fact, available to RAG and tab 10 candidate matching. This is an explicit publication into the local knowledge base, NOT issuance of an official document. Existing case review must be redone after repinning. If the new metric label collides with another source, normal V0.8 conflict review applies. Only the generated summary for that register, period, scope and target case is replaced on refresh; other source pins remain unchanged.
- Changing an included row, adding a late row, voiding, changing register definition or invalidating origin facts blocks old source use. An unrelated scope or period does not invalidate it. Recalculate and republish; inspect tab 08/10 before exporting. Tab 11's dossier check distinguishes file integrity and current source/graph pins; old files may be intact yet stale. A historical export is not erased or silently rewritten.

## Test and acceptance

```sh
python -m unittest discover -s tests -q
# Linux GUI smoke with Xvfb
xvfb-run -a python tests/gui_smoke_v09.py
```

411/411 Python tests (357 V0.8 + 54 new) passed; one actual Tk GUI flow passed on Linux with mocked modal confirmations: create register, record, period report, real XLSX, publish into case, real DOCX via template bundle, stale detection and republish. Six catalog examples also validated. All synthetic data. See TEST_RESULTS_V09.txt and GUI_RESULTS_V09.txt.

## Limits

No live Ollama inference, native macOS build, legal/specialized format certification, security accreditation, encrypted active workspace or multi-user permissions. No automatic official issuance; no confidential or restricted records. SQLite hashes and encrypted backups are not protection from someone who can rewrite all data. The register cap is 5,000 latest records; XLSX imports max 5,000 rows/100 columns. Large imports or repeated origin graph verification may need optimization. Current V0.9 core covers single-register period aggregation, not arbitrary joins, rolling stock balances, automatic repeated Word rows or autonomous semantic mapping. Validate period basis, units, double counting, stock vs flow, and specialist templates with a reviewer.
