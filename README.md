# 🎙️ Awaaz Saathi (आवाज़ साथी)

Built by Tarun Sharma and Claude.

**Fill government forms by speaking, in your own language.**

Millions of people in India can speak Hindi, Tamil or Bengali perfectly well but can't read the English forms they need for a ration card, a pension or an address change. Today they depend on a relative or pay an agent, and often have to share their Aadhaar number and other private details to get it done. Awaaz Saathi ("voice companion") lets them do it themselves:

- **Speak in your own language**: Hindi, English, Bengali, Marathi, Tamil, Telugu, Gujarati, Kannada or Punjabi. The browser turns speech into text, and Claude works out which answer goes in which field, even when several come in one sentence ("शहर सीतापुर, ज़िला सीतापुर, उत्तर प्रदेश, पिन 261001").
- **It talks back**: every reply is read aloud, one or two short questions at a time, in simple words.
- **It checks every answer**: a mobile number must have 10 digits, a PIN code 6, an Aadhaar number must pass its checksum, dates can't be in the future. If something is wrong it says so out loud and asks again.
- **It reads the whole form back** line by line, highlighting each one, so the person can check it without reading.
- **Your Aadhaar and mobile numbers never reach the AI.** They are found and swapped for placeholders like `[AADHAAR_1]` on the server before anything is sent to Claude, and put back afterwards.
- **A printable practice copy** to take to a Common Service Centre (CSC) or office. Nothing is ever submitted to a government website.

It also comes as an **MCP server** (use it inside Claude Desktop or Claude Code), a **Claude Skill** (use it in Claude.ai) and a **command line tool**.

> Awaaz Saathi fills **practice copies** of simplified forms modelled on common Indian government forms. It is not a government service, cannot submit applications and does not decide eligibility.

| Choose language and form | Talk | Checks and privacy | Read back and confirm | Practice copy |
|---|---|---|---|---|
| ![Home](docs/screenshots/1-home.png) | ![Conversation](docs/screenshots/2-conversation.png) | ![Privacy and checks](docs/screenshots/4-privacy-and-checks.png) | ![Read back](docs/screenshots/3-filled-and-read-back.png) | ![Practice copy](docs/screenshots/5-practice-copy.png) |

---

## Quick start

You need Python 3.10 or newer, and Chrome, Edge or Safari for voice input (any browser works if you type).

```bash
git clone <this repository>
cd awaaz-saathi
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Try it without an API key (demo mode)

```bash
AWAAZ_DEMO_MODE=1 uvicorn app:app        # Windows PowerShell: $env:AWAAZ_DEMO_MODE=1; uvicorn app:app
```

Open http://localhost:8000, pick a form and press **Start**. Each press of the mic (or the "Next demo line" button) plays the next line of a fictional Hindi conversation. The Claude call is the only thing that is scripted: the number hiding, the checks (watch the address form reject a 9-digit mobile number), the spoken replies, the read-back and the practice copy all run for real.

### Run it for real

Sign in to the Claude API with `ant auth login` (no key to copy), or create an API key at [platform.claude.com](https://platform.claude.com) and set it:

```bash
export ANTHROPIC_API_KEY=sk-ant-...   # Windows PowerShell: $env:ANTHROPIC_API_KEY="sk-ant-..."
uvicorn app:app
```

Choose a language, press the mic and talk. Allow microphone access when the browser asks. Tick **Hands-free** to have the mic open again after each reply, so the whole form can be filled without touching the screen.

---

## Use it inside Claude (MCP server)

The MCP server gives Claude these tools: `list_forms`, `fill_form` (pass what the person said; call again to continue), `correct_field`, `read_back`, `check_value` and `forget`.

**Claude Code**

```bash
claude mcp add awaaz-saathi -- /full/path/to/awaaz-saathi/.venv/bin/python /full/path/to/awaaz-saathi/mcp_server.py
```

**Claude Desktop**: add this to `claude_desktop_config.json` (Settings → Developer → Edit Config):

```json
{
  "mcpServers": {
    "awaaz-saathi": {
      "command": "/full/path/to/awaaz-saathi/.venv/bin/python",
      "args": ["/full/path/to/awaaz-saathi/mcp_server.py"],
      "env": { "ANTHROPIC_API_KEY": "sk-ant-..." }
    }
  }
}
```

Then, with Claude Desktop's voice dictation, say: *"Help my grandmother fill the old-age pension form in Hindi. She says: मेरा नाम कमला बाई है…"*

## Use it in Claude.ai (Skill)

The folder [`skills/voice-form-filler`](skills/voice-form-filler) is a Claude Skill. Zip that folder and upload it in Claude.ai under **Settings → Capabilities → Skills**. Claude will then fill forms by conversation in the same way (one or two questions at a time, the same field rules, masked numbers, a read-back, and a refusal to take OTPs or PINs), and it works with the Claude app's voice mode. No server needed.

## Command line

```bash
python -m awaaz forms
python -m awaaz fill ration_card --lang hi        # type what you would say
python -m awaaz fill old_age_pension --demo       # scripted, no API key
```

---

## How it works

```
 🎙️ person speaks ──► browser speech-to-text (Web Speech API, hi-IN, ta-IN, ...)
                              │ text
                              ▼
                ┌──────────────────────────────┐
                │ privacy.py: Aadhaar and       │  "आधार 9999 4105 7058"
                │ mobile numbers → placeholders │   → "आधार [AADHAAR_1]"
                └──────────────────────────────┘
                              │ redacted text + form state
                              ▼
                ┌──────────────────────────────┐   structured output (FormTurn):
                │ Claude API, claude-opus-5-5   │   which field gets which value,
                │ adaptive thinking, low effort │   how to say it back, and the
                └──────────────────────────────┘   next question in their language
                              │
                              ▼
                ┌──────────────────────────────┐
                │ placeholders → real digits;   │  wrong length, bad checksum,
                │ validate.py checks each value │  future date → asked again aloud
                └──────────────────────────────┘
                              │
                              ▼
         🔊 browser speech synthesis reads the reply, then the whole form back
```

- **`awaaz/forms.py`**: the three practice forms (address update, ration card, old-age pension) and their fields, with English and Hindi labels.
- **`awaaz/schema.py`**: the `FormTurn` shape Claude returns each turn. It is sent to the Claude API as a JSON schema, so every answer has exactly this structure.
- **`awaaz/privacy.py`**: finds Aadhaar and mobile numbers (including Devanagari digits and numbers split by spaces) and swaps them for placeholders.
- **`awaaz/validate.py`**: the checks, including the Verhoeff checksum used by Aadhaar numbers, with messages in English and Hindi so they can be spoken.
- **`awaaz/filler.py`**: one turn of the conversation, and the read-back.
- **`app.py`** and **`static/`**: the web app. Plain JavaScript with the browser's own speech recognition and speech synthesis, so there is nothing to install and no audio goes through this server.
- **`mcp_server.py`**, **`skills/voice-form-filler/`**, **`awaaz/__main__.py`**: the MCP server, the Skill and the CLI.
- **`samples/demo/`**: the fictional demo conversations.

### Why Claude, and why the checks

Speech-to-text in Indian languages is messy: names come out misspelled, numbers arrive as words, and people answer three questions at once or correct themselves halfway ("nahin, naam Suresh hai"). Rule-based form fillers break on this. Claude handles it well and also transliterates names into the Roman spellings English forms need. But a form is only useful if every value is right, so the model is never the last word: each value is checked in plain Python, low-confidence values are highlighted for the person to confirm, and the person hears the whole form before confirming.

## Privacy

- **Voice**: speech-to-text happens in the browser. In Chrome and Edge the browser sends the audio to Google's or Microsoft's speech service; this app never receives audio. Typing avoids this.
- **Aadhaar and mobile numbers** are hidden from Claude, shown masked on screen (`XXXX XXXX 7058`) and read aloud as only the last four digits. Corrections typed into the form go straight to the form and are not sent to Claude.
- **Nothing is stored**: no database, no files, no logs of what people say. A form is kept in the server's memory and forgotten after 30 minutes, on restart, or when the person presses **Forget me**.
- **The rest of the conversation** (names, addresses) is sent to the Claude API to be understood. Anthropic's API does not train on API data by default; see Anthropic's privacy policy for retention.
- **OTPs, PINs and card numbers**: Claude is told never to ask for them and to warn the person if they offer one (the pension demo shows this).

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests use a fake Claude client, so they run without an API key. They check, among other things, that Aadhaar and mobile numbers never appear in what is sent to Claude, that every demo conversation fills every required field, and that read-backs never speak a full number.

## Built with

- **Claude Code**: used to design, write and test the whole project
- **Claude API**: structured outputs, adaptive thinking, effort control, streaming and server-side refusal fallback, with `claude-opus-5-5`
- **MCP**: the Model Context Protocol server in `mcp_server.py`
- **Agent Skills**: the `voice-form-filler` Skill
- **Web Speech API**: the browser's own speech recognition and speech synthesis

## Limitations

- The forms are simplified practice forms, not the official ones, and fields differ between states.
- Speech recognition quality depends on the browser, the microphone and the language. Firefox has no built-in speech recognition. Some devices have no voice installed for some languages, so replies are shown as text only.
- Numbers spoken as words ("नौ आठ सात…") are understood by Claude but can't be hidden from it, because the redaction looks for digits. The browser usually writes spoken numbers as digits.
- Field labels and spoken error messages are in English and Hindi. In other languages Claude writes the conversation and the read-back, but a rejected value's message is in English. The greetings in the other seven languages should be checked by native speakers.

## Licence

MIT. See [LICENSE](LICENSE).
