"""Command line: fill a practice form by typing, turn by turn.

    python -m awaaz forms
    python -m awaaz fill ration_card --lang hi
    python -m awaaz fill ration_card --demo
"""

import argparse
import sys

import anthropic

from . import demo, filler
from .filler import FillerError, FormSession
from .forms import FORMS, get_form
from .prompts import LANGUAGES


def main() -> int:
    p = argparse.ArgumentParser(prog="awaaz", description="Fill practice government forms by talking.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("forms", help="List the forms")
    f = sub.add_parser("fill", help="Fill a form, one message at a time")
    f.add_argument("form_id", choices=sorted(FORMS))
    f.add_argument("--lang", default="hi", choices=sorted(LANGUAGES))
    f.add_argument("--demo", action="store_true", help="Play the scripted demo conversation (no API key)")
    args = p.parse_args()

    if args.cmd == "forms":
        for form in FORMS.values():
            print(f"{form.id:18} {form.title_en} / {form.title_hi}")
        return 0

    s = FormSession(form=get_form(args.form_id), lang="hi" if args.demo else args.lang)
    print(f"Saathi: {s.greeting()}")
    step = 0
    try:
        while True:
            if args.demo:
                scripted = demo.step(s.form.id, step)
                if scripted is None:
                    break
                said, planned = scripted
                print(f"You:    {said}")
                r = filler.take_turn(s, said, scripted=planned)
            else:
                try:
                    said = input("You:    ")
                except EOFError:
                    break
                if said.strip().lower() in ("quit", "exit"):
                    break
                r = filler.take_turn(s, said)
            step += 1
            print(f"Saathi: {r['reply']}")
            if r["complete"]:
                break
        print()
        for line in filler.readback(s, use_claude=not args.demo)["lines"]:
            print(f"  {line['label']}: {line['value']}")
    except FillerError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except anthropic.APIError as exc:
        print(f"Claude API error: {exc}", file=sys.stderr)
        return 1
    except TypeError as exc:
        if "auth" not in str(exc).lower():
            raise
        print("No Claude API credentials. Run `ant auth login` or set ANTHROPIC_API_KEY, or use --demo.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
