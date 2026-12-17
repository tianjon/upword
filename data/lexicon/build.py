"""Reproduce the two indexes from the checked 2022 curriculum transcription."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from supplement import supp

ROOT = Path(__file__).resolve().parent
PDF_SHA256 = "59ec3971e0dbd6ca487c4e4972cbc80effaf2fd62418d07e5f62c6698fa222fb"
ROWS_PER_PAGE = (
    7, 56, 54, 56, 54, 56, 56, 54, 55, 54, 56, 52, 55, 54, 51, 54, 56,
    54, 52, 56, 55, 52, 54, 56, 56, 54, 55, 54, 53, 54, 15,
)


def expand(token, n, page):
    """Asterisks mark the primary list. Parentheses and slashes belong to the same entry."""
    star = token.endswith('*')
    token = token.removesuffix('*')
    display = token.replace('_', ' ').replace('/', ' / ').replace('(', ' (').replace(',', ', ')
    head, _, tail = token.partition('(')
    head, *alts = head.split('/')
    word = head.replace('_', ' ')
    if tail:
        other = tail.rstrip(')').removeprefix('=').removeprefix('pl._')
        if word == 'mother':
            other = 'mum,mom'
        if word == 'according':
            other = 'according_to'
        alts.extend(t.removeprefix('AmE_').replace('_', ' ') for t in other.replace('/', ',').split(','))
    return dict(id=n, word=word, display=display, primary=star, page=page, variants=alts)


def records(filename):
    words = []
    for row in (ROOT / filename).read_text(encoding='utf-8').splitlines():
        if row.strip():
            page, *tokens = row.split()
            for token in tokens:
                words.append(expand(token, len(words)+1, int(page)))
    return words


def validate(words):
    primary = records('primary.txt')
    heads = [entry['word'] for entry in words]
    assert len(words) == len(set(heads)) == 1600
    assert len(primary) == 505
    assert [w['word'] for w in primary] == [w['word'] for w in words if w['primary']]
    assert [w['page'] for w in words] == [
        page for page, count in enumerate(ROWS_PER_PAGE, 98) for _ in range(count)
    ]
    assert len([w for w in words if w['variants']]) == 69
    assert 'miss' in heads and 'Miss' in heads
    gloss_path = ROOT / 'gloss.json'
    if gloss_path.exists():
        gloss = json.loads(gloss_path.read_text(encoding='utf-8'))
        assert set(gloss) == set(heads)
        assert all(isinstance(v, str) and v.strip() for v in gloss.values())
    assert Counter(r['page'] for r in supp) == dict(zip(range(128, 138), (20, 38, 28, 36, 39, 22, 24, 24, 24, 12)))
    assert len(set(r['word'] for r in supp)) == len(supp) == 267
    verbs = [r for r in supp if r['group'] == '不规则动词']
    assert len(verbs) == 106
    assert all(r['word'] in heads and r['participle'] and r['past'] for r in verbs)
    assert {r['word'] for r in supp if r['group'] != '不规则动词' and r['word'] in heads} == {
        'China', 'Chinese', 'English'
    }
    print('Main list matches all 31 source page counts and the independent Level 2 transcript.')
    print('1600 headwords = 505 primary + 1095 additional. 267 auxiliary rows = 161 topics + 106 verb rows.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true', help='Read-only comparison with the two existing files')
    parser.add_argument('--source', type=Path, help='Also verify that the reference PDF is the scanned edition used here')
    args = parser.parse_args()
    if args.source:
        if hashlib.sha256(args.source.read_bytes()).hexdigest() != PDF_SHA256:
            raise ValueError('This PDF differs from the 2022 reference file. Verify its page order and vocabulary.')
        print('Official PDF fingerprint matched.')
    words = records('headwords.txt')
    validate(words)
    for dest, rows in (('national.json', words), ('supplement.json', supp)):
        path = ROOT / dest
        text = json.dumps(rows, ensure_ascii=False, indent=2) + '\n'
        if args.check:
            assert text == path.read_text(encoding='utf-8'), f'Stale or edited file: {dest}'
        else:
            path.write_text(text, encoding='utf-8')


if __name__ == '__main__':
    main()
