# Source review / phase 1

Only independently written code; source projects referenced for design, not copied wholesale.

| Project | Reviewed material | Adopted design |
|---|---|---|
| [vbhc](https://github.com/quangminhdc25-code/vbhc) | README, SKILL.md, mcp/README.md | Workflow, templates, organization config, folder management, source-change detection |
| [nd30](https://github.com/kanazawahere/nd30) | README, scripts/learn_template.py, scripts/validate_docx.py | Separate formatting validation from language model; inspect sample |
| [ND30_Skills](https://github.com/TheDevio/ND30_Skills) | README | Keep original files; validator loop |
| [mof-writing-crew](https://github.com/pdoc81/mof-writing-crew) | README, agents/ijah.md | Versioned source, effective status, quote verification and applicability review |
| [official-letter-skill](https://github.com/Bugu1012/official-letter-skill) | README, SKILL.md | Correspondence purpose, administrative relationship, incoming reference; local taxonomy is not foreign law |
| [llm-report-generation](https://github.com/JohannesJolkkonen/llm-report-generation) | README | Dynamic preview and structured report; avoid external API dependencies |
| [Automated-Government-Correspondence-System](https://github.com/cibwachira/Automated-Government-Correspondence-System) | index.html lines 1–70 | A4 preview idea; external CDNs and foreign format not adopted |
| [meeting-action-items-extraction](https://github.com/vanthuc2503/meeting-action-items-extraction) | README | Structured extraction and human review; avoid hosted APIs |

Tests execute the pure rule core only. Search is lexical retrieval, not semantic embedding. Exact quote matching is not entailment or legal validation. All fixtures synthetic. The 14 letter intents are proposed use cases, not an official statutory taxonomy. The repo is public; do not commit real records.
