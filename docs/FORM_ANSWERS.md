# Claude Student Builds: draft form answers

These are drafts. Rewrite them in your own words, especially "How did you build it?", because it should describe what you actually did.

**Title**
Awaaz Saathi: fill government forms by speaking, in your own language

**Category**
Social impact

**How did you build it?** (a few sentences)
Many people in India can't read the English forms they need for a ration card, a pension or an address change, so they rely on agents and end up handing over their Aadhaar number to strangers. I built Awaaz Saathi with Claude Code: you speak in Hindi or one of eight other Indian languages, the browser turns your speech into text, and Claude works out which answer goes in which field, even when you give several at once or correct yourself. It replies out loud, checks every value (10-digit mobile, 6-digit PIN code, the Aadhaar checksum, no future dates) and reads the whole form back before you confirm and print a practice copy. Before anything is sent to the Claude API, Aadhaar and mobile numbers are swapped for placeholders on the server, so the AI never sees them, and nothing is saved. It uses the Claude API's structured outputs and adaptive thinking, and I also made it an MCP server for Claude Desktop and Claude Code, and a Claude Skill for Claude.ai. I chose the problem, designed the privacy approach and the practice-only safety rules (no submitting to real government sites, never asking for OTPs or PINs), and tested it with fictional conversations.

**Which Claude products did you use?**
Claude Code, Claude API, MCP, Skills

**Repo link**
https://github.com/Tarun070/awaaz-saathi

**Photos or video (optional)**
Upload the five screenshots in `docs/screenshots/`. A 60 second screen recording with sound is much better for this project, because the voice is the point: with an API key set, choose Hindi, press the mic, say your name, a made-up mobile number and an address in one go, then press "Read it back" and let it speak.
