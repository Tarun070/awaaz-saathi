# Awaaz Saathi: notes for Claude Code

- Python 3.10+. Install with `pip install -r requirements-dev.txt`; run tests with `pytest` (no API key needed, tests use a fake client).
- Run the app with `uvicorn app:app --reload`; `AWAAZ_DEMO_MODE=1` plays the scripted conversations in `samples/demo/`.
- `awaaz/schema.py` (`FormTurn`) is the contract between Claude and the app. If you change it, update the demo JSON files and `static/app.js`.
- Privacy rule: Aadhaar and mobile numbers must never reach the model. `privacy.Vault.redact` runs before every Claude call and `FormSession.for_claude` shows placeholders for stored sensitive values. Keep the tests that assert this.
- Every value goes through `validate.check` before it lands on the form. Error messages have English and Hindi versions because they are read aloud.
- Forms are practice forms. Never add code that submits to a real government website, and keep the "practice copy, not an official form" notice on every surface.
- Default model is `claude-opus-5-5` (override with `AWAAZ_MODEL`). Don't add `temperature` or thinking budgets: the model rejects them.
- Demo data is fictional. Demo Aadhaar numbers are test-style numbers starting 9999.
