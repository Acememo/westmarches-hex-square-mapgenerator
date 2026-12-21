"""Interface translations.

Every piece of interface text goes through _() (or _n() for text that depends on a
number). The English text is the key. Translations live in locales/:

    locales/messages.json   the English texts, in a fixed order
    locales/<code>.tsv      one line per translated text: <index> TAB <translation>

A missing translation falls back to English, and a translation whose {placeholders}
don't fit falls back to English too, so a slip in a catalogue never stops the app.
Text with a number has its forms separated by '|' (English: "one|other"); each
language picks its form with its own plural rule.
"""
import json
import locale
import os
import sys

LANGUAGES = [
    ('en', 'English'),
    ('es', 'Español'),
    ('fr', 'Français'),
    ('de', 'Deutsch'),
    ('pt', 'Português (Brasil)'),
    ('it', 'Italiano'),
    ('nl', 'Nederlands'),
    ('pl', 'Polski'),
    ('ru', 'Русский'),
    ('uk', 'Українська'),
    ('tr', 'Türkçe'),
    ('zh', '中文（简体）'),
    ('ja', '日本語'),
    ('ko', '한국어'),
]
LANGUAGE_NAMES = dict(LANGUAGES)


def _base_dir():
    # PyInstaller unpacks data files under sys._MEIPASS
    return getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))


LOCALE_DIR = os.path.join(_base_dir(), 'locales')

_lang = 'en'
_catalog = {}
_messages = None


def _plural_index(lang, n):
    n = abs(int(n))
    if lang in ('zh', 'ja', 'ko'):
        return 0
    if lang in ('fr', 'pt'):
        return 0 if n <= 1 else 1
    if lang in ('ru', 'uk'):
        if n % 10 == 1 and n % 100 != 11:
            return 0
        if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            return 1
        return 2
    if lang == 'pl':
        if n == 1:
            return 0
        if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            return 1
        return 2
    return 0 if n == 1 else 1


def messages():
    """The English texts in catalogue order."""
    global _messages
    if _messages is None:
        try:
            with open(os.path.join(LOCALE_DIR, 'messages.json'), encoding='utf-8') as f:
                _messages = json.load(f)
        except (OSError, ValueError):
            _messages = []
    return _messages


def load_catalog(code):
    """{English text: translation} for a language ({} for English or a missing file)."""
    if code == 'en':
        return {}
    msgs = messages()
    out = {}
    try:
        with open(os.path.join(LOCALE_DIR, f'{code}.tsv'), encoding='utf-8') as f:
            for line in f:
                line = line.rstrip('\n')
                if not line or line.startswith('#') or '\t' not in line:
                    continue
                idx, text = line.split('\t', 1)
                try:
                    i = int(idx)
                except ValueError:
                    continue
                if 0 <= i < len(msgs) and text:
                    src = msgs[i]
                    text = text.replace('\\n', '\n')
                    # Editors often drop spaces at the ends of a line: keep the English ones.
                    tail = src[len(src.rstrip(' ')):]
                    if tail and not text.endswith(' '):
                        text += tail
                    out[src] = text
    except OSError:
        pass
    return out


def set_language(code):
    global _lang, _catalog
    if code not in LANGUAGE_NAMES:
        code = 'en'
    _lang = code
    _catalog = load_catalog(code)


def get_language():
    return _lang


def system_language():
    """The computer's language if the app has it, else English."""
    try:
        loc = locale.getlocale()[0] or os.environ.get('LANG', '') or ''
    except ValueError:
        loc = os.environ.get('LANG', '')
    code = loc.replace('-', '_').split('_')[0].lower()
    names = {'english': 'en', 'spanish': 'es', 'french': 'fr', 'german': 'de', 'portuguese': 'pt',
             'italian': 'it', 'dutch': 'nl', 'polish': 'pl', 'russian': 'ru', 'ukrainian': 'uk',
             'turkish': 'tr', 'chinese': 'zh', 'japanese': 'ja', 'korean': 'ko'}
    code = names.get(code, code)
    return code if code in LANGUAGE_NAMES else 'en'


def _fmt(template, fallback, kw):
    if not kw:
        return template
    try:
        return template.format(**kw)
    except (KeyError, IndexError, ValueError):
        return fallback.format(**kw)


def _(text, **kw):
    """Translate an interface text; {name} placeholders are filled from kw."""
    return _fmt(_catalog.get(text, text), text, kw)


def _n(forms, n, **kw):
    """Translate text that depends on a number: forms is "one|other" in English.

    {n} in the text is the number."""
    kw.setdefault('n', n)
    eng = forms.split('|')
    eng_form = eng[0] if (n == 1 or len(eng) == 1) else eng[1]
    tr = _catalog.get(forms)
    if not tr:
        return _fmt(eng_form, eng_form, kw)
    parts = tr.split('|')
    form = parts[min(_plural_index(_lang, n), len(parts) - 1)]
    return _fmt(form, eng_form, kw)


def N_(text):
    """Mark a text for translation without translating it yet (for constants)."""
    return text
