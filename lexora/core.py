"""Pure domain logic. No GUI, network, or operating-system calls."""
from dataclasses import dataclass, asdict
from difflib import SequenceMatcher
import re
import unicodedata
import uuid


def normalize(value):
    if value.isascii():
        return value.lower()
    return ''.join(c for c in unicodedata.normalize('NFKD', value.casefold())
                   if not unicodedata.combining(c))


def uid():
    return uuid.uuid4().hex


def group_path(value):
    return '/'.join(p.strip() for p in value.split('/') if p.strip())


def hotkey(value):
    """Canonical, intentionally small cross-platform shortcut vocabulary."""
    parts = [p.strip().lower() for p in value.split('+') if p.strip()]
    if not parts:
        return ''
    aliases = {'control': 'ctrl', 'win': 'super', 'meta': 'super'}
    parts = [aliases.get(p, p) for p in parts]
    mods = ['ctrl', 'alt', 'shift', 'super']
    keys = [p for p in parts if p not in mods]
    if (len(set(parts)) != len(parts) or len(keys) != 1 or
            not re.fullmatch(r'[a-z0-9]|f(?:[1-9]|1[0-2])', keys[0]) or
            not set(parts).intersection({'ctrl', 'alt', 'super'})):
        raise ValueError('Shortcut: Ctrl/Alt/Super + A–Z, 0–9 or F1–F12')
    return '+'.join([m for m in mods if m in parts] + keys)


@dataclass
class Trigger:
    id: str
    name: str
    command: str
    text: str
    group: str = ''
    shortcut: str = ''
    enabled: bool = True
    uses: int = 0
    last_used: float = 0.0

    def checked(self):
        if not all(isinstance(x, str) for x in (self.id, self.name, self.command, self.text, self.group, self.shortcut)):
            raise ValueError('Invalid field type')
        self.name, self.command = self.name.strip(), self.command.strip()
        self.group, self.shortcut = group_path(self.group), hotkey(self.shortcut)
        if not self.id or not self.name or not self.command or not self.text.strip():
            raise ValueError('Name, command and text are required')
        if len(self.command) > 80 or any(c.isspace() for c in self.command):
            raise ValueError('Command must contain 1–80 non-space characters')
        if '\x00' in self.text or len(self.text) > 200000:
            raise ValueError('Invalid or excessively long text')
        if type(self.enabled) is not bool or type(self.uses) is not int or self.uses < 0 or not isinstance(self.last_used, (float, int)):
            raise ValueError('Invalid metadata')
        return self

    def dict(self):
        return asdict(self)


def fields(text):
    return [(m.start(), m.end(), text[max(0, m.start()-35):m.start()] + ' ⟦…⟧ ' + text[m.end():m.end()+35])
            for m in re.finditer(re.escape('[edit]'), text)]


def fill(text, values):
    parts = text.split('[edit]')
    if len(parts) != len(values) + 1:
        raise ValueError('Incorrect field count')
    return ''.join(p + (values[i] if i < len(values) else '') for i, p in enumerate(parts))


def _direct_rank(q, s):
    if q == s: return (4, 1.)
    if s.startswith(q): return (3, 1.)
    if q in s: return (2, 1.)
    return (0, 0.)


def _approx_rank(q, s):
    if not 2 <= len(q) <= 80: return (0, 0.)
    # Bound fuzzy work even for long templates; direct matching covers all text.
    words = re.findall(r'\S+', s[:4000])[:120]
    # Deduplicate after truncation, preserving the original 120-word budget.
    candidates = dict.fromkeys(w[:max(2, len(q)+2)] for w in words)
    score = max((SequenceMatcher(None, q, w, autojunk=False).ratio() for w in candidates), default=0.)
    return (1, score) if score >= .65 else (0, 0.)


def rank(query, text):
    q, s = normalize(query), normalize(text)
    direct = _direct_rank(q, s)
    return direct if direct[0] else _approx_rank(q, s)


def search(items, query='', group=None, contextual=False, prefix=':', usage=True, include_disabled=False):
    result = []
    q = normalize(query)
    # Per-query bounded cache: no library content survives this search.
    approximate = {}
    def cached_approx(value):
        key = value[:4000]
        if key in approximate:
            return approximate[key]
        score = _approx_rank(q, key)
        if len(approximate) < 512:
            approximate[key] = score
        return score

    for t in items:
        if not t.enabled and not include_disabled: continue
        if group is not None and not (t.group == group or t.group.startswith(group + '/')): continue
        if contextual:
            if not t.command.startswith(prefix): continue
            values = [t.command[len(prefix):], t.name]
        else:
            values = [t.command, t.name, t.group, t.shortcut, t.text]
        if q:
            normalized = []
            score = (0, 0.)
            for value in values:
                if not value:
                    continue
                value = normalize(value)
                normalized.append(value)
                score = max(score, _direct_rank(q, value))
                if score[0] == 4:
                    break  # Exact match cannot be improved by another field.
            if not score[0]:
                score = max((cached_approx(value) for value in normalized), default=(0, 0))
        else: score = (2,1)
        if score[0]: result.append((t, score))
    result.sort(key=lambda x: (-x[1][0], -x[1][1], -x[0].uses if usage else 0,
                               -x[0].last_used if usage else 0, normalize(x[0].name), x[0].id))
    return [t for t, _ in result]


class PrefixBuffer:
    """Only retains a bounded candidate after the user types the prefix."""
    def __init__(self, prefix=':'):
        self.prefix = prefix
        self.reset()

    def reset(self):
        self.candidate = None
        self.tail = ''

    def feed(self, char):
        if char == '\b':
            if self.candidate is not None:
                self.candidate = self.candidate[:-1]
                if not self.candidate.startswith(self.prefix): self.reset()
            else: self.tail = self.tail[:-1]
        elif not char or char.isspace() or not char.isprintable(): self.reset()
        elif self.candidate is not None:
            self.candidate += char
            if len(self.candidate) > 80: self.reset()
        else:
            self.tail = (self.tail + char)[-len(self.prefix):]
            if self.tail == self.prefix: self.candidate = self.prefix
        return self.candidate
