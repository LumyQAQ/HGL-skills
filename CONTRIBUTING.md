# Contributing

This repository is primarily maintained by Ziran Feng / yydhYYDH.

Before proposing changes:

- Keep every skill self-contained under `skills/<skill-name>/`.
- Preserve copyright notices in `LICENSE`, `COPYRIGHT.md`, each `SKILL.md`, and scripts.
- Do not add private transcripts, paid-course full text, secrets, credentials, or personal data.
- Run validation before submitting changes:

```bash
python3 scripts/validate_package.py
```

Skill descriptions should start with `Use when...` and describe trigger conditions rather than summarizing the workflow.
