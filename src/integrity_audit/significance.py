"""Local screening of published results. No inference of intent."""
import math
import re

from .stats import _student_t_sf_two_sided, _betainc

NUMBER = r"(?:\d{1,10}(?:\.\d{1,12})?|\.\d{1,12})(?:[eE][+-]?\d{1,3})?"
P = re.compile(r"(?i)(?<![\w-])p(?:[- ]?value)?\s*(<=|>=|[=<>≤≥])\s*(" + NUMBER +
               r")(?![\w]|\.\d|,\d|\s*[×x]\s*10)")
STAT = re.compile(r"(?i)\b(t|f|r|z|χ²?|chi[- ]?square(?:d)?|x²)\s*"
                  r"(?:\(\s*(\d{1,6})(?:\s*,\s*(\d{1,6}))?\s*\))?"
                  r"\s*=\s*([+-]?" + NUMBER + r")\s*[,;:]?\s*$")
SPECIAL = re.compile(r"(?i)\b(?:one[- ](?:sided|tailed)|single[- ]tailed|directional test|"
                     r"adjusted|corrected|bonferroni|holm|fdr|permutation|bootstrap|spearman|"
                     r"mann[- ]whitney|wilcoxon|greenhouse|multiple comparisons|false discovery)\b")
CUES = {
    "Near-miss wording": r"\b(?:marginally significant|approach(?:ed|ing|es) significance|"
                           r"trend (?:toward[s]?|for) (?:statistical )?significance|nearly significant)\b",
    "Subgroup or exploratory analysis": r"\b(?:post[- ]hoc|exploratory|subgroup) (?:subgroup )?"
                                        r"(?:analys(?:is|es)|comparisons?|tests?)\b",
    "Outcome change": r"\b(?:chang\w*|switch\w*|replac\w*|redefin\w*) (?:the |our )?primary (?:outcome|endpoint)"
                      r"|\bprimary (?:outcome|endpoint) (?:was |had been )?(?:changed|switched|replaced|redefined)",
    "Exclusions": r"\b(?:excluded|removed) (?:\d+ |some )?(?:participants|patients|subjects|outliers)"
                  r"|\b(?:participants|patients|subjects|outliers) (?:were |had been )?excluded\b",
    "Interim or stopping decision": r"\b(?:interim analys(?:is|es)|stopped early|early stopping|optional stopping)\b",
}
CUES = {name: re.compile(expr, re.I) for name, expr in CUES.items()}


def chi_tail(df, value):
    # Half-integer gamma recurrence for integer degrees of freedom.
    if value == 0:
        return 1.
    x = value / 2
    a = .5 if df % 2 else 1.
    prob = math.erfc(math.sqrt(x)) if df % 2 else math.exp(-x)
    while a < df / 2:
        prob += math.exp(a * math.log(x) - x - math.lgamma(a + 1))
        a += 1
    return min(1., prob)


def half_unit(token):
    base, _, exp = token.lower().partition('e')
    return .5 * 10. ** (int(exp or 0) - len(base.partition('.')[2]))


def recalc(match, op, token):
    kind, first, second, number = match.groups()
    kind = kind.lower()
    a, b = int(first or 0), int(second or 0)
    value, p = float(number), float(token)
    if max(a, b) > 10000 or abs(value) > 1e6 or 'e' in number.lower():
        return None
    if kind == 't' and a and not second:
        tail = lambda x: _student_t_sf_two_sided(x, a)
    elif kind == 'z' and not first:
        tail = lambda x: math.erfc(x / math.sqrt(2))
    elif kind == 'r' and a and not second and abs(value) < 1:
        tail = lambda x: _betainc(a / 2, .5, max(0, 1 - x*x))
    elif kind == 'f' and a and b and value >= 0:
        tail = lambda x: _betainc(b / 2, a / 2, b / (b + a*x))
    elif kind.startswith(('χ', 'chi', 'x')) and 0 < a <= 500 and not second and value >= 0:
        tail = lambda x: chi_tail(a, x)
    else:
        return None
    value = abs(value)
    delta = half_unit(number)
    low, high = tail(value + delta), tail(max(0., value - delta))
    estimate = tail(value)
    if not 0 <= low <= estimate <= high <= 1:
        return None
    tolerance = half_unit(token) if op == '=' else 0.
    lower = 0 if op in ('<', '≤', '<=') else max(0., p - tolerance)
    upper = 1 if op in ('>', '≥', '>=') else min(1., p + tolerance)
    issue = 'Compatible with rounding'
    if low > upper + 1e-10 or high < lower - 1e-10:
        issue = 'Check arithmetic'
        if ((upper < .05 or (op == '<' and p == .05)) and low > .05 or
                lower >= .05 and high < .05):
            issue = 'Opposite sides of .05'
    return dict(result=issue, calculated=estimate, interval=[low, high])


class Screen:
    def __init__(self):
        self.items = []
        self.methods = {}
        self.scanned = self.exact = self.border = self.pairs = self.skipped = 0
        self.limited = False

    def scan(self, text, location):
        if self.limited or not text or not text.strip():
            return
        if self.scanned + len(text) > 3000000:
            text = text[:3000000-self.scanned]
            self.limited = True
        self.scanned += len(text)
        text = ' '.join(text.replace('−','-').split())
        if not text:
            return
        method = re.search(r"(?i)greenhouse|huynh|bonferroni|holm[- ]|false discovery|"
                           r"one[- ](?:sided|tailed)|adjusted p[- ]?values?|multiple testing correction", text)
        if method:
            self.methods.setdefault(method.group().lower(), location)
        for name, regex in CUES.items():
            hit = regex.search(text)
            if hit and len(self.items) >= 500:
                self.limited = True
                return
            if hit:
                self.items.append(dict(location=location, result=name,
                                       evidence=text[max(0,hit.start()-55):hit.end()+65]))
        for m in P.finditer(text):
            if len(self.items) >= 500:
                self.limited = True
                break
            op, token = m.groups()
            p = float(token)
            if not 0 <= p <= 1 or ('e' in token.lower() and abs(int(token.lower().split('e')[1])) > 100):
                continue
            near = op == '=' and .04 <= p < .05
            self.exact += int(op == '=')
            self.border += int(near)
            stat = STAT.search(text[max(0,m.start()-85):m.start()])
            info = None
            if stat:
                if not SPECIAL.search(text[max(0,m.start()-160):m.end()+100]):
                    try:
                        info = recalc(stat, op, token)
                    except (ArithmeticError, ValueError):
                        pass
                if info:
                    self.pairs += 1
                else:
                    self.skipped += 1
            if near or stat:
                self.items.append(dict(location=location, near=near,
                                       evidence=(stat.group() if stat else '')+m.group(),
                                       **(info or {'result':'Check test assumptions' if stat else 'Near .05'})))

    def emit(self, audit):
        if not self.scanned and audit.report.get("kind") not in ("DOI", "PDF"):
            return
        # A correction can be disclosed far from the statistic, including later in a PDF.
        held = 0
        if self.methods or self.limited:
            for item in self.items:
                if item['result'] in ('Check arithmetic', 'Opposite sides of .05'):
                    item['result'] = 'Check methods before comparing'
                    held += 1
        issues = sum(x['result'] in ('Check arithmetic','Opposite sides of .05') for x in self.items)
        flips = sum(x['result']=='Opposite sides of .05' for x in self.items)
        prompts = sum(x['result'] in CUES for x in self.items)
        state = 'review' if issues or prompts or self.border else 'gap' if self.limited or held or not self.pairs or self.skipped else 'checked'
        summary = (f'{self.pairs} recalculated · {issues} to verify · {flips} crossing .05 · '
                   f'{self.border} of {self.exact} exact p-values just below .05')
        if prompts:
            summary += f' · {prompts} wording cues'
        if held:
            summary += f' · Withheld {held}'
        if self.limited:
            summary += ' · partial scan'
        scope = "Available text and tables only. Repeated mentions can appear more than once."
        if audit.report.get("kind") == "DOI" and not any(
                e["check"] == "Open full text" and e["state"] == "checked" for e in audit.entries):
            scope = "Full text unavailable or incomplete. Upload the PDF for better coverage."
            if state == "checked":
                state = "gap"
        audit.add('Statistical reporting', summary, dict(items=self.items, scope=scope, exact=self.exact,
                  borderline=self.border, recalculated=self.pairs, mismatches=issues, flips=flips,
                  skipped=self.skipped, limited=self.limited, held=held, methods=self.methods, prompts=prompts), state)
