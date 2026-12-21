"""Check every language catalog against locales/messages.json.

Run from the project folder:  python tests/check_translations.py
Reports texts a language is missing, placeholders that do not match English,
plural texts with the wrong number of forms, and texts that fail to format.
Exits with status 1 if anything is wrong.
"""
import json
import os
import string
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import i18n  # noqa: E402

FORMS = {'zh': 1, 'ja': 1, 'ko': 1, 'ru': 3, 'uk': 3, 'pl': 3}


def fields(text):
    return sorted({f for _lit, f, _spec, _conv in string.Formatter().parse(text) if f})


def main():
    msgs = json.load(open(os.path.join(ROOT, 'locales', 'messages.json'), encoding='utf-8'))
    plural = {m for m in msgs if '|' in m}
    problems = 0
    for code, _name in i18n.LANGUAGES:
        if code == 'en':
            continue
        cat = i18n.load_catalog(code)
        missing = [m for m in msgs if m not in cat]
        if missing:
            problems += len(missing)
            print(f'{code}: {len(missing)} missing, e.g. {missing[0]!r}')
        for src, tr in cat.items():
            forms = tr.split('|') if src in plural else [tr]
            if src in plural and len(forms) != FORMS.get(code, 2):
                problems += 1
                print(f'{code}: wrong plural forms for {src!r}')
            for form in forms:
                try:
                    want = set(fields(src.split('|')[-1] if src in plural else src))
                    have = set(fields(form))
                except ValueError as e:
                    problems += 1
                    print(f'{code}: bad braces in {form!r}: {e}')
                    continue
                if have - want or (src not in plural and have != want):
                    problems += 1
                    print(f'{code}: placeholders {sorted(have)} != {sorted(want)} in {form!r}')
                    continue
                try:
                    form.format(**{f: 1.5 for f in want | {'n'}})
                except (ValueError, KeyError, IndexError) as e:
                    problems += 1
                    print(f'{code}: does not format: {form!r} ({e})')
            if src.startswith(' ') != tr.startswith(' ') and code not in ('zh', 'ja', 'ko'):
                problems += 1
                print(f'{code}: leading space differs for {src!r}')
            if src.endswith(' ') != tr.endswith(' '):
                problems += 1
                print(f'{code}: trailing space differs for {src!r}')
    print('OK' if not problems else f'{problems} problem(s)')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
