"""Locate and classify whole tokens for the print and interactive editions."""
import re

AUX = {
    'do', 'does', "don't", "doesn't", 'did', "didn't", 'am', 'is', 'are', "isn't", "aren't",
    'was', 'were', "wasn't", "weren't", 'will', "won't", 'shall', 'would', "wouldn't",
    'have', 'has', "haven't", "hasn't", 'had', "hadn't", 'not', 'going', 'to',
}
ADVERBS = {'already','yet','just','ever','never','lately','always','usually','often'}
TIME = re.compile(
    r'^(?:since|for|before|by|while|when|until|if|as soon as|at ten|in April|yesterday|'
    r'this morning|every morning|that afternoon|right now|so far|April)\b|\bago$', re.I)


def target_spans(text: str, targets: list[str]) -> list[tuple[int, int, str]]:
    """Offsets refer to the original sentence, preserving punctuation and word lookup."""
    result = []
    cursor = 0
    for target in targets:
        rule = re.compile(r"(?<![a-zA-Z'’])" + re.escape(target) + r"(?![a-zA-Z'’])")
        hit = rule.search(text, cursor)
        if not hit:
            raise ValueError(f"No whole-word target {target!r} after position {cursor} in {text!r}")
        cursor = hit.end()
        if TIME.search(target):
            result.append((*hit.span(), 'time'))
            continue
        words = list(re.finditer(r"\S+", target))
        last = len(words) - 1
        if last and words[last].group().lower() in {'in', 'to', 'ill'}:
            last -= 1
        for i, part in enumerate(words):
            word = part.group().lower().replace('’', "'")
            if word in ADVERBS:
                role = 'time'
            elif i == last:
                role = 'verb'
            elif i < last and (word in AUX or re.search(r"'(?:ll|m|re|ve|s)$", word)):
                role = 'aux'
            else:
                continue
            result.append((hit.start()+part.start(), hit.start()+part.end(), role))
    return result
