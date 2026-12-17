"""Compile START.html and render all 5 print-ready PDF deliverables with embedded fonts and PDF bookmarks."""
from __future__ import annotations

from functools import lru_cache
import html
import json
import re
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path
from os.path import relpath
from urllib.parse import quote
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from pypdf import PdfReader, PdfWriter

from pypdf.annotations import Link

from grammar_marks import target_spans
from timelines import timeline_svg
from practice_data import PRETEST_ITEMS, FINAL_EXAM_MC, FINAL_EXAM_CLOZE, SOUND_FAMILIES
from build_comic import detect_panel_boxes, encode_webp, build_lemmatizer

from paths import ROOT, OUTPUT, licensed_html

BOOK_JSON = OUTPUT / "Comic-Tenses.json"
LIT_JSON = ROOT / "data/comic-tenses/literary_lexicon.json"
NAT_JSON = ROOT / "data/lexicon/national.json"
GLOSS_JSON = ROOT / "data/lexicon/gloss.json"
ASSETS_DIR = ROOT / "assets/comic-tenses"
FONTS_DIR = ROOT / "assets/fonts"
START_TPL = ROOT / "scripts/start.html"
OUT_START = OUTPUT / "START.html"
PDF_DIR = OUTPUT / "pdf"

def esc(v: object) -> str:
    return html.escape(str(v or ""), quote=True)


def furi(path: Path) -> str:
    # Private print sheets live alongside the generated fonts directory.
    base = _STATIC_FONTS["title"].parent.parent
    return quote(Path(relpath(path, base)).as_posix(), safe="/")


def prepare_static_fonts(chars: str, cache_dir: Path) -> dict[str, Path]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    full_chars = "".join(sorted(set(chars))) + "".join(chr(i) for i in range(32, 592))
    specs = [
        ("cn_reg", FONTS_DIR / "NotoSansSC.ttf", 405, True),
        ("title", FONTS_DIR / "NotoSerifSC.ttf", 730, True),
        ("cn_bold", FONTS_DIR / "NotoSansSC.ttf", 665, True),
        ("en_reg", FONTS_DIR / "SourceSerif4.ttf", 430, False),
        ("en_bold", FONTS_DIR / "SourceSerif4.ttf", 720, False),
        ("en_ital", FONTS_DIR / "SourceSerif4-Italic.ttf", 430, False),
    ]
    out_paths: dict[str, Path] = {}
    for tag, src_font, weight, do_subset in specs:
        dst = cache_dir / f"{tag}.ttf"
        tt = TTFont(str(src_font), recalcTimestamp=False)
        if do_subset:
            sub = subset.Subsetter()
            sub.populate(text=full_chars)
            sub.subset(tt)
        if "fvar" in tt:
            axes = {axis.axisTag: axis.defaultValue for axis in tt['fvar'].axes}
            axes["wght"] = weight
            if "opsz" in axes:
                axes["opsz"] = 15 if tag != 'en_ital' else 20
            instantiateVariableFont(tt, axes, inplace=True)
        tt.save(str(dst))
        out_paths[tag] = dst
    out_paths["ipa"] = FONTS_DIR / "IPA.ttf"
    return out_paths


_STATIC_FONTS: dict[str, Path] = {}


def font_faces_css() -> str:
    return f"""
@font-face {{
  font-family: 'UpTitle';
  src: url('{furi(_STATIC_FONTS["title"])}') format('truetype');
  font-weight: 600 900;
}}
@font-face {{
  font-family: 'UpNoto';
  src: url('{furi(_STATIC_FONTS["cn_reg"])}') format('truetype');
  font-weight: 400;
}}
@font-face {{
  font-family: 'UpNoto';
  src: url('{furi(_STATIC_FONTS["cn_bold"])}') format('truetype');
  font-weight: 600 900;
}}
@font-face {{
  font-family: 'UpSerif';
  src: url('{furi(_STATIC_FONTS["en_reg"])}') format('truetype');
  font-weight: 400;
  font-style: normal;
}}
@font-face {{
  font-family: 'UpSerif';
  src: url('{furi(_STATIC_FONTS["en_bold"])}') format('truetype');
  font-weight: 600 900;
  font-style: normal;
}}
@font-face {{
  font-family: 'UpSerif';
  src: url('{furi(_STATIC_FONTS["en_ital"])}') format('truetype');
  font-weight: 400 700;
  font-style: italic;
}}
@font-face {{
  font-family: 'UpIPA';
  src: url('{furi(_STATIC_FONTS["ipa"])}') format('truetype');
  font-weight: normal;
}}
"""


def format_en_with_targets(text: str, targets: list[str]) -> str:
    pieces = []
    cursor = 0
    for start, end, role in target_spans(text, targets):
        pieces.append(esc(text[cursor:start]))
        pieces.append(f'<span class="g-{role}">{esc(text[start:end])}</span>')
        cursor = end
    pieces.append(esc(text[cursor:]))
    return ''.join(pieces)



PRINT_CSS = Path(__file__).with_name('print.css')
VOLUMES = (
    ('00-Start-Guide', '使用指南', 'Study Guide', 2),
    ('01-Comic-Tenses-Storybook', '故事与语法', 'Storybook', 36),
    ('02-Comic-Tenses-Workbook', '练习册', 'Workbook', 21),
    ('03-Comic-Tenses-Vocabulary', '词汇手册', 'Vocabulary', 20),
    ('04-Comic-Tenses-Answer-Key', '答案与解析', 'Answer Key', 10),
)


def page_header(vol: int, right: str = '') -> str:
    _, label, english, _ = VOLUMES[vol]
    return f'''<header class="running"><span><b>漫画英语时态</b><i></i>{vol:02d}　{label}</span>
      <span>{esc(right) if right else f'<em class="en">{english}</em>'}</span></header>'''


def page_footer(vol: int, page: int, note: str = '') -> str:
    _, label, _, total = VOLUMES[vol]
    back = '<span data-page="3">返回目录</span>' if vol == 1 and page != 3 else ''
    link = ' data-page="2"' if (vol, page) == (0, 1) else ''
    return f'''<footer class="running bottom"><span{link}>{esc(note) if note else esc(label)}</span>
      <span>{back}<span class="folio"><b>{page:02d}</b> / {total:02d}</span></span></footer>'''


def print_document(body: str) -> str:
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
      <style>{font_faces_css()}{PRINT_CSS.read_text(encoding='utf-8')}</style>
      </head><body>{body}</body></html>"""


@lru_cache(maxsize=None)
def panels(path: Path) -> list[list[float]]:
    return detect_panel_boxes(path)


def artwork(ch: dict, num: int, *, web: bool = False) -> str:
    """Show a single frame using the same bounds as the interactive reader."""
    path = ASSETS_DIR / ch['imageFile']
    x, y, w, h = panels(path)[num - 1]
    # Inset just inside the hand-drawn ink edge so no adjacent frames leak in.
    x, y, w, h = x + .55, y + .8, w - 1.1, h - 1.6
    src = encode_webp(path, 740, 82) if web else furi(path)
    return (f'<div class="frame-art" style="aspect-ratio:{w * 1.5:.5f}/{h:.5f}">'
            f'<img src="{src}" alt="{esc(ch["panels"][num - 1]["scene"])}" '
            f'style="width:{10000 / w:.5f}%;left:{-100 * x / w:.5f}%;top:{-100 * y / h:.5f}%"></div>')


def index_sections(data: dict, mode: str) -> str:
    """One editorial index shared by the printed guide, the book and the offline library."""
    out = []
    art_refs = [(4, 3), (7, 2), (11, 3), (14, 1)]
    for act, (an, panel) in zip(data['acts'], art_refs, strict=True):
        number, topic = act['title'].split(' · ')
        illustration = artwork(data['chapters'][an-1], panel, web=mode == 'web')
        rows = []
        for ch in data['chapters']:
            if ch['actId'] != act['id']:
                continue
            n = ch['num']
            p = 2 * n + 2
            work = ch['classic']['workZh'].replace('&', '、')
            intro = data['toc'][n-1]
            assert n == intro['num']
            attr = f' data-page="{p}"' if mode == 'book' else ''
            tag = 'a' if mode == 'web' else 'div'
            if mode == 'web':
                attr = f' href="Comic-Tenses.html#ch-{n:02d}"'
            where = ('<span class="go" aria-hidden="true">→</span>' if mode == 'web'
                     else f'<span class="pages">{p:02d}–{p+1:02d}</span>' if mode == 'book'
                     else f'<span class="pages">{p:02d}–{p+1:02d}</span><span class="pages">{n+2:02d}</span>')
            rows.append(f'''<{tag} class="ix-row"{attr}>
              <span class="ix-no en">{n:02d}</span>
              <div class="ix-work"><b>{esc(ch['title'])}</b><small>{esc(work)}</small></div>
              <div class="ix-skill"><span>{esc(intro['tenseZh'])}</span><small>{esc(intro['difficulty'])}</small></div>
              {where}</{tag}>''')
        out.append(f'''<section class="act" style="--act:{act['accent']}">
          <div class="act-intro">
            <div><span class="act-num">{number}</span><h3>{topic}</h3>
            <em class="en">{esc(act['en'])}</em></div>
            {illustration}
          </div><div class="ix-list">{''.join(rows)}</div>
        </section>''')
    return ''.join(out)


def contents(data: dict, vol: int) -> str:
    guide = vol == 0
    cols = '<span>读本</span><span>练习</span>' if guide else '<span>页码</span>'
    title = '章节索引' if guide else '目录'
    note = '读本、练习两栏为对应的页码。词汇手册第 1 至 16 页与章号相同。' if guide else '第 36 页收录八种时态的用法和例句。'
    return f'''<section class="sheet contents {'guide-index' if guide else 'book-index'}" data-label="Contents">
      {page_header(vol)}
      <div class="heading"><h2>{title}</h2><em class="en">Contents</em></div>
      <div class="ix-labels"><span>单元</span><span>章</span><span>故事与出处</span><span>语法重点</span>{cols}</div>
      <main class="ix-main">{index_sections(data,'guide' if guide else 'book')}</main>
      {page_footer(vol,2 if guide else 3,note)}
    </section>'''


def html_00_start_guide(data: dict) -> str:
    summaries = (
        '左页是四格漫画和双语对白。<br>右页是时间轴、句型和原著选段。',
        '先做 16 道起始测试题，或直接选章练习。<br>每章有 10 道选择题和 3 道填空题。',
        '按章整理单词、音标和搭配。<br>第 17 页起收录常用短语和不规则动词表。',
        '按练习册的题号查答案、读解析。<br>各章最后附一段口语示例。'
    )
    rows = ''.join(f'''<div class="guide-entry">
       <span class="en">{i:02d}</span><b>{VOLUMES[i][1]}</b>
       <p>{text}</p><small>{VOLUMES[i][3]} 页</small></div>'''
       for i,text in enumerate(summaries,1))
    front = f'''<section class="sheet guide-front" data-label="Study guide">
      {page_header(0)}
      <div class="guide-lead">
        <div>
          <p class="motto en">Classic Tales in Time</p>
          <h1>漫画英语时态</h1>
          <p class="guide-deck">十六章故事，八种英语时态</p>
          <p>福格先生每天几点喝茶？<br>白兔跑过时，爱丽丝正在做什么？<br>时间机器又是什么时候消失的？</p>
          <p>读一段对话，先想象故事发生的时间，<br>再看看英语里的动词怎样变化。</p>
        </div>
        <img class="guide-cover" src="{furi(ASSETS_DIR/'cover.jpg')}" alt="手持怀表的白兔与时钟拱门">
      </div>
      <div class="guide-list">
        <h2>分册说明</h2>
        {rows}
      </div>
      <div class="sample">
        <h2>试读一章</h2>
        <div><p class="sample-step">第 7 章　白兔突然跑过的时候</p>
          <p class="en">Alice <b>was sitting</b> by the river when a White Rabbit <b>ran</b> past her.</p>
          <p>翻到读本第 16 页，找出爱丽丝正在做的事，再看白兔做了什么。<br>做完练习册第 9 页，可在答案与解析第 5 页核对。</p>
        </div>
      </div>
      <div class="guide-modes">
        <p><b>离线阅读</b>打开 START.html，按章阅读、听读或查词。朗读使用设备上的语音。</p>
        <p><b>纸质阅读</b>读本按 A4 双面打印，沿长边翻页，每章的故事与语法正好左右相对。</p>
      </div>
      {page_footer(0,1,'下一页　章节索引')}
    </section>'''
    return print_document(front + contents(data, 0))


def frontispiece(data: dict) -> str:
    return f'''<section class="sheet cover" data-label="Cover">
      <img src="{furi(ASSETS_DIR/'cover.jpg')}" alt="白兔、怀表与花园中的拱门">
      <div class="cover-title" data-page="3">
        <div class="volume">01　故事与语法</div>
        <h1>漫画英语时态</h1>
        <p class="en">Classic Tales in Time</p>
      </div>
    </section>
    <section class="sheet method" data-label="Reading guide">
      {page_header(1,'阅读方法')}
      <div>
        <h2>从画面里找时间</h2>
        <p class="standfirst">当白兔跑过时，爱丽丝在做什么？先看图，再读下面的两句话。</p>
      </div>
      <div class="method-art">
        {artwork(data['chapters'][6],1)}
        {artwork(data['chapters'][6],2)}
      </div>
      <div class="demonstration">
        <div><p class="en"><span class="g-time">That afternoon</span>, Alice <span class="g-aux">was</span> <span class="g-verb">sitting</span> by the river.</p>
        <p>那天下午，爱丽丝正坐在河边。</p></div>
        <div><p class="en">She <span class="g-aux">was</span> <span class="g-verb">sitting</span> there <span class="g-time">when</span> a White Rabbit <span class="g-verb">ran</span> past.</p>
        <p>她正坐在那里，一只白兔从她身旁跑过。</p></div>
      </div>
      <div class="legend">
        <h3>三种标记怎么读？</h3>
        <div><span class="g-time en">That afternoon</span><b>时间线索</b><p>故事发生在过去。第二句里的 when 连接了两个动作。</p></div>
        <div><span class="g-aux en">was</span><b>助动词</b><p>was 和 sitting 放在一起，表示在过去某一刻正在做的事。</p></div>
        <div><span class="g-verb en">sitting / ran</span><b>动词形式</b><p>坐着是持续的动作，跑过是这个过程中发生的一件事。</p></div>
      </div>
      <div class="read-hint">
        <h3>换一个时间试试</h3>
        <p>如果镜头拍的是此刻的爱丽丝，第一句话里的 was sitting 要怎么改？</p>
        <p class="en">Look! Alice <b>is sitting</b> by the river.</p>
      </div>
      {page_footer(1,2,'例句改写自第 7 章　《爱丽丝梦游仙境》')}
    </section>'''


def overview() -> str:
    items = [
       ('01–02','一般现在时','习惯或固定安排','The train leaves at eight every morning.','每天早上八点发车。','leaves'),
       ('03–04','现在进行时','说话时正在发生','Look! The train is leaving now.','看，火车正在开出车站。','is leaving'),
       ('05–06','一般过去时','过去发生的事','The train left at eight yesterday.','昨天火车是八点开的。','left'),
       ('07–08','过去进行时','过去某一刻正在发生','The train was leaving when I reached the platform.','我到站台时，火车正在出站。','was leaving'),
       ('09–11','一般将来时','预测、计划或决定','The train will leave in ten minutes.','火车十分钟后开。','will leave'),
       ('12','过去将来时','从过去看当时的将来','He said the train would leave at eight.','他说火车会在八点开。','would leave'),
       ('13–15','现在完成时','过去的动作影响现在','The train has already left. We need to wait.','火车已经开了。我们得等下一班。','has already left'),
       ('16','过去完成时','比另一个过去动作更早','The train had left before we got there.','我们到那里之前，火车就已经开了。','had left')]
    rows = ''.join(f'''<div class="review-row" data-page="{2*int(ch[:2])+2}">
        <span class="en">{ch}</span><div><b>{name}</b><small>{use}</small></div>
        <div><p class="en">{sent.replace(target, '<strong>'+target+'</strong>')}</p><small>{cn}</small></div></div>'''
        for ch,name,use,sent,cn,target in items)
    return f'''<section class="sheet review" data-label="Reference">
      {page_header(1, '时态速查')}
      <div class="heading"><h2>同一列火车，八种时态</h2></div>
      <p class="standfirst">把目光放在动词 leave 上。说话的时间和想强调的事情变了，动词也跟着变。</p>
      <div class="review-main">
        <div class="review-labels"><span>章节</span><span>时态与用法</span><span>例句</span></div>
        {rows}
      </div>
      <div class="read-hint">
        <h3>再看两个容易混淆的说法</h3>
        <p><b class="en">The train left at eight.</b>　说的是过去的发车时间，回答“几点开的”。</p>
        <p><b class="en">The train has left.</b>　说的是车已经不在站台了，回答“现在还赶得上吗”。</p>
      </div>
      {page_footer(1,36,'综合练习见练习册第 19、20 页')}
    </section>'''


def story_page(ch: dict, act: dict) -> str:
    n = ch['num']
    sg = ch['styleGuide']
    kind = dict(sketchbook='宁宁手账',detective='侦探笔记',witty='学姐旁批',director='导演手记')[sg['styleId']]
    entries = []
    for panel in ch['panels']:
        i=panel['num']
        dialog = ''.join(f'''<div class="speech">
             <p class="en"><b class="role">{esc(ln["speaker"])}</b>{format_en_with_targets(ln["en"],ln["targets"])}</p>
             <p class="cn">{esc(ln["zh"])}</p>
           </div>''' for ln in panel['lines'])
        entries.append(f'''<div class="story-row">
           <div class="scene">{artwork(ch,i)}
             <div><b class="en">{i:02d}</b>{esc(panel['scene'])}</div>
           </div>
           <div class="dialog">{dialog}</div>
        </div>''')
    return f'''<section class="sheet story ch-{n:02d}" data-label="Ch{n:02d}-Story" style="--act:{act['accent']}">
      {page_header(1,act['title']+'　 /　'+ch['grammar']['tenseZh'])}
      <div class="story-title"><span class="en">{n:02d}</span><h2>{esc(ch['title'])}</h2>
        <em class="en">{esc(ch['enTitle'])}</em></div>
      <div class="intro-note"><p><b>{kind}</b>{esc(sg['hookBody'])}</p></div>
      <div class="story-body">{''.join(entries)}</div>
      <div class="say"><b>说一说</b><p>{esc(ch['speak']['prompt'])}</p></div>
      {page_footer(1,2*n+2,'第 '+str(n)+' 章　'+ch['classic']['workZh'].replace('&','、'))}
    </section>'''


def rule_lines(text: str) -> str:
    """Where a rule has several sentences, break at the most even sentence boundary."""
    options = [m.end() for m in re.finditer('。', text) if m.end() < len(text)]
    if not options:
        return esc(text)
    def width(value):
        return sum(.54 if ch.isascii() else 1 for ch in value)
    cut = min(options, key=lambda i: abs(width(text[:i]) - width(text[i:])))
    return esc(text[:cut]) + '<br>' + esc(text[cut:])


def grammar_page(ch: dict, act: dict) -> str:
    n=ch['num']
    cl=ch['classic']
    g=ch['grammar']
    bridge=ch['l1Bridge']
    fix=g['pitfall']
    forms=''.join(f'''<tr><th>{esc(m['rule'])}</th><td class="en">{esc(m['pairs'])}</td></tr>''' for m in g['transforms'])
    paras=''.join(f'''<div><p class="en">{format_en_with_targets(ex['en'],ex['targets'])}</p>
        <p class="cn">{esc(ex['zh'])}</p></div>''' for ex in cl['excerpt'])
    slots = ' '.join(f'<span><b>{esc(s["role"])}</b> <span class="en">{esc(s["text"])}</span></span>'
                     for s in cl['skeleton']['slots'])
    title = cl['workZh'].replace('&','、')
    ref = cl['authorZh']
    year = f"　{cl['year']}" if n != 16 else ''
    return f'''<section class="sheet grammar ch-{n:02d}" data-label="Ch{n:02d}-Grammar" style="--act:{act['accent']}">
      {page_header(1, f"第 {n} 章　"+ch['title'])}
      <div class="grammar-main">
        <section class="lesson-intro">
          <h2>{esc(bridge['title'])}</h2>
          <p>{rule_lines(g['coreRule'])}</p>
          <div class="axis">
            <p class="en">{esc(g['chant'])}</p>
            {timeline_svg(g['timelineType'])}
          </div>
          <p class="signals"><b>常见表达</b>　<span class="en">{esc('　·　'.join(g['signals']))}</span></p>
        </section>
        <section class="usage">
          <h3>句型与用法</h3>
          <table><tbody>{forms}</tbody></table>
        </section>
        <section class="bilingual">
          <h3>英汉对照</h3>
          <p>{esc(bridge['cnHabit'])}<br>{esc(bridge['enLogic'])}</p>
          <div class="compare">
            <div><b>误写</b><span class="en">{esc(fix['wrong'])}</span></div>
            <div><b>改正</b><span class="en">{esc(fix['right'])}</span></div>
          </div>
          <p>{esc(fix['why'])}</p>
        </section>
        <section class="literature">
          <div class="lit-heading"><h3>原著选读</h3><b>{esc(title)}</b><span>{esc(ref+year)}</span></div>
          {paras}
          <div class="parsing">{slots}</div>
          <p class="detail"><b>句法</b>　{esc(bridge['linkedSyntax'])}</p>
        </section>
      </div>
      {page_footer(1,2*n+3,f'配套练习　第 {n+2} 页　　　词汇手册　第 {n} 页')}
    </section>'''


def html_01_storybook(data: dict) -> str:
    acts={a['id']:a for a in data['acts']}
    spreads = ''.join(story_page(c,acts[c['actId']])+grammar_page(c,acts[c['actId']]) for c in data['chapters'])
    return print_document(frontispiece(data)+contents(data, 1)+spreads+overview())


def blank_line(prompt: str, writing: bool) -> str:
    """Keep the verb prompt and its space on the same line."""
    if writing:
        return re.sub(r'______\s*(\([^()]+\))?', r'<span class="response"><i></i> \1</span>', esc(prompt))
    return esc(prompt).replace('______','<span class="gap"></span>')


def exercise(item: dict, number: int) -> str:
    opts = item.get('opts') or item.get('choices')
    prompt = item.get('q') or item['prompt']
    choices = ''
    if opts:
        choices = '<div class="choices en">' + ''.join(
            f'<span><b>{letter}</b>{esc(opt)}</span>' for letter,opt in zip('ABC',opts,strict=True)) + '</div>'
    return f'''<div class="exercise {'choice-q' if opts else 'written-q'}">
        <span class="q-no en">{number:02d}</span>
        <div><p class="en">{blank_line(prompt,not opts)}</p>{choices}</div>
    </div>'''


def test_sheet(items: list[dict], page: int, tag: str, title: str, hint: str,
               bottom: str, mark: str='') -> str:
    qs=''.join(exercise(it,it['num']) for it in items)
    kind = 'pre' if page<=2 else 'final'
    return f'''<section class="sheet paper test {kind}" data-label="Workbook-{page}">
      {page_header(2,tag)}
      <div class="heading"><h2>{title}</h2><aside>姓名　<i class="field"></i>　 日期　<i class="field"></i></aside></div>
      <p class="exam-hint">{hint}</p>
      <div class="exercise-list">{qs}</div>
      {f'<div class="score">{mark}</div>' if mark else ''}
      {page_footer(2,page,bottom)}
    </section>'''


def worksheet(ch: dict) -> str:
    n=ch['num']
    cf=ch['cliffhanger']
    warmup=''.join(f'<div class="option en"><b>{letter}</b>{esc(opt)}</div>' for letter,opt in zip('AB',cf['choices'],strict=True))
    groups=[]
    number = 1
    for r in ('round1','round2','round3','round4'):
        section=ch['drills'][r]
        title=section['title'].replace(' · ','　')
        qs=''.join(exercise(it,i) for i,it in enumerate(section['items'],number))
        number+=len(section['items'])
        groups.append(f'''<section class="exercise-block {r}"><h3>{esc(title)}</h3>{qs}</section>''')
    return f'''<section class="sheet paper unit" data-label="Workbook-Ch{n:02d}">
      {page_header(2,f'第 {n} 章　'+ch['grammar']['tenseZh'])}
      <div class="heading"><h2>{esc(ch['title'])}</h2><aside>日期　<i class="field"></i>　 答对　<i class="field number"></i> / 13</aside></div>
      <div class="opening"><p><b>读图热身</b>　{esc(cf['question'])}</p>{warmup}</div>
      <div class="exercise-list">{''.join(groups)}</div>
      <div class="score"><span>需要再练的题号<span class="score-line"></span></span><span>复习日期<span class="score-line short"></span></span></div>
      {page_footer(2,n+2,f'读本　第 {2*n+2}–{2*n+3} 页　　　答案与解析　第 {(n+1)//2+1} 页')}
    </section>'''


def html_02_workbook(data: dict) -> str:
    first=test_sheet(PRETEST_ITEMS[:8], 1,'起始测试　 /　上','起始测试',
                     '共 16 题。选择合适的答案，圈出选项。遇到拿不准的题，在题号旁做个记号。',
                     '第 9–16 题在下一页，完成两页后再核对答案。')
    second=test_sheet(PRETEST_ITEMS[8:],2,'起始测试　 /　下','起始测试',
                      '继续完成第 9 至 16 题。核对时，根据答案页上的章号查找对应的故事。','答案与解析　第 1 页',
                      '<span>答对　　　 / 16</span><span>准备再读的章节<span class="score-line"></span></span>')
    units=''.join(worksheet(c) for c in data['chapters'])
    part1=test_sheet(FINAL_EXAM_MC,19,'综合练习　 /　选择题','综合练习',
                     '一　选择合适的答案。留意每段话发生的时间，有些题目中包含两个动作。','第 11–20 题在下一页。')
    part2=test_sheet(FINAL_EXAM_CLOZE,20,'综合练习　 /　填空题','综合练习',
                     '二　根据括号里的提示填空。需要时写出助动词、否定词或介词。','答案与解析　第 10 页',
                     '<span>选择题　　　 / 10</span><span>填空题　　　 / 10</span><span>每题 5 分　　　合计　　　 / 100</span>')
    entries=''.join('<div class="log-row"><span></span><div></div><span class="checks"><i></i><i></i><i></i><i></i></span></div>' for _ in range(9))
    log=f'''<section class="sheet paper log" data-label="Review log">
      {page_header(2,'复习记录')}
      <div class="heading"><h2>错句改写</h2><aside>日期　<i class="field"></i></aside></div>
      <p class="exam-hint">记下章号和题号，圈出时间线索，重新写出句子。可以在第 1、3、7、14 天遮住答案再试一次，完成后在相应的方框里打勾。</p>
      <div class="log-body">
        <div class="log-row log-top"><span>章号与题号</span><span>改写的句子</span><span class="checks"><span>1 天</span><span>3 天</span><span>7 天</span><span>14 天</span></span></div>
        {entries}
      </div>
      {page_footer(2,21,'复习记录页可单独打印。')}
    </section>'''
    return print_document(first+second+units+part1+part2+log)


def key_row(it: dict, n: int) -> str:
    opts=it.get('opts') or it.get('choices')
    if opts:
        idx=it['ans'] if 'ans' in it else it['answer']
        answer=f'<b>{"ABC"[idx]}</b> {esc(opts[idx])}'
    elif 'accepted' in it:
        # Do not list the same answer twice just because typed input also accepts lower case.
        forms={s.lower():s for s in reversed(it['accepted'])}
        answer=esc(' / '.join(reversed(forms.values())))
    else:
        answer=esc(it['ans'])
    return (f'<div class="key-row {"selection" if opts else "written"}">'
            f'<span class="en">{n:02d}</span><span class="en answer">{answer}</span>'
            f'<span>{esc(it["why"])}</span></div>')


def unit_key(ch: dict) -> str:
    n=ch['num']
    warm='AB'[ch['cliffhanger']['answer']]
    items=[it for r in ('round1','round2','round3','round4') for it in ch['drills'][r]['items']]
    rows=''.join(key_row(it,i) for i,it in enumerate(items,1))
    return f'''<section class="unit-key">
      <div class="key-title"><h3><span class="en">{n:02d}</span>{esc(ch['title'])}</h3>
        <span>练习册　第 {n+2} 页　　　热身题　<b class="en">{warm}</b></span>
      </div>
      <div class="key-group">{rows}</div>
      <div class="model"><b>口语示例</b><span class="en">{esc(ch['speak']['model'])}</span></div>
    </section>'''


def html_04_answer_key(data: dict) -> str:
    before=[]
    for it in PRETEST_ITEMS:
        n=it['ch']
        opt=it['ans']
        before.append(f'''<div class="key-row"><span class="en">{it['num']:02d}</span>
          <span class="en answer"><b>{'ABC'[opt]}</b> {esc(it['opts'][opt])}</span>
          <span>{esc(it['why'])}</span><span data-page="{(n+1)//2+1}">第 {n} 章</span></div>''')
    front=f'''<section class="sheet key key-test start-key" data-label="Key-Pretest">
      {page_header(4, '练习册　第 1–2 页')}
      <div class="heading"><h2>起始测试</h2><em class="en">Answer Key</em></div>
      <p class="key-how">核对答案后，在原句中圈出时间线索，再找出主语和动词。右栏列出了对应的复习章节。</p>
      <div class="key-labels"><span>题号</span><span>参考答案</span><span>解析</span><span>复习章节</span></div>
      <div class="key-group">{''.join(before)}</div>
      {page_footer(4,1,'第 2–9 页　分章练习解析　　　第 10 页　综合练习解析')}
    </section>'''
    pairs=[]
    for i in range(0,len(data['chapters']),2):
        items=''.join(unit_key(ch) for ch in data['chapters'][i:i+2])
        pairs.append(f'''<section class="sheet key" data-label="Key-Ch{i+1:02d}-{i+2:02d}">
           {page_header(4, f'分章练习　 /　第 {i+1}、{i+2} 章')}
           <div class="ak-main">{items}</div>
           {page_footer(4,i//2+2,'第 1–10 题为选择题，第 11–13 题为填空题。')}
        </section>''')
    rows=''.join(key_row(it,it['num']) for it in FINAL_EXAM_MC+FINAL_EXAM_CLOZE)
    last=f'''<section class="sheet key key-test end-key" data-label="Key-Mixed">
       {page_header(4, '练习册　第 19–20 页')}
       <div class="heading"><h2>综合练习</h2><aside>选择题　01–10　　　填空题　11–20</aside></div>
       <div class="key-labels"><span>题号</span><span>参考答案</span><span>解析</span></div>
       <div class="key-group">{rows}</div>
       {page_footer(4,10,'斜线按顺序分隔各空的答案。')}
    </section>'''
    return print_document(front+''.join(pairs)+last)


def example_index(data: dict, lexicon: list[dict]) -> dict:
    """Index complete comic sentences. Never cut a word at a fixed character limit."""
    from collections import defaultdict
    _, lemma=build_lemmatizer(lexicon)
    index=defaultdict(list)
    for ch in data['chapters']:
        for panel in ch['panels']:
            for line in panel['lines']:
                for sent in re.split(r"(?<=[?!.])(?<!Mr\.)(?<!Dr\.)(?<!Mrs\.)(?<!St\.)\s+(?=[A-Z])",line['en']):
                    if len(sent)>105:
                        continue
                    for match in re.finditer(r"[A-Za-z]+(?:['’][A-Za-z]+)*",sent):
                        w=lemma(match[0])

                        if not w or (match[0]=='Bell' and sent[:match.start()].endswith('Tinker ')):
                            continue
                        if match[0].lower().endswith('ly') and not w['word'].lower().endswith('ly'):
                            continue
                        if w['word'].lower()=='empty' and 'empty his' in sent:
                            continue
                        index[w['word'].lower()].append((ch['num'],sent,match.span()))
    return index


def vocab_page(ch: dict, index: dict, words: dict, ipa: dict) -> str:
    n=ch['num']
    rows=[]
    seen=set()
    for kv in ch['keyWords']:
        word=kv['word']
        k=word.lower()
        pron=ipa[k]['ipa']
        note=kv['note'].split('：',1)[-1]
        extra=''
        if '→' in note:
            extra=note.replace(' → ', ' → ')
            note=words[k]
        # The chapter-specific sense comes first, especially for "bank".
        note=re.sub(r'（.*?）','',note)
        if k=='bank': note='河岸' if n==2 else '银行'
        candidates=sorted(index.get(k,[]),key=lambda x:(x[0]!=n,len(x[1])))
        sight=''
        for ref, sentence, (start,end) in candidates:
            if len(seen) >= 6:
                break
            if sentence not in seen and (k!='bank' or n==ref):
                seen.add(sentence)
                marked=esc(sentence[:start])+'<strong>'+esc(sentence[start:end])+'</strong>'+esc(sentence[end:])
                sight=f'<p class="sighting en"><small>第 {ref} 章</small>{marked}</p>'
                break
        rows.append(f'''<div class="term">
            <div><b class="en lemma">{esc(word)}</b><span class="ipa">{esc(pron)}</span></div>
            <div class="meaning">{esc(note)}<span class="en">{esc(extra)}</span></div>
            <div><span class="phrase en">{esc(kv["phrase"])}</span>{sight}</div>
            <i class="check"></i></div>''')
    cluster=[]
    for w in ch['wordCluster']['words']:
        # Print the English collocation on its own line, then its Chinese meaning.
        match=re.match(r"([^\u4e00-\u9fff（]+)\s*(.+)",w['note'])
        assert match, w
        example,meaning=match.groups()
        meaning=meaning.replace('！','').replace('永远用复数','用复数')
        cluster.append(f'''<div class="cluster-word"><b class="en">{esc(w['word'])}</b>
                         <div><p class="en">{esc(example.strip())}</p><p>{esc(meaning)}</p></div></div>''')
    return f'''<section class="sheet vocab" data-label="Vocabulary-Ch{n:02d}">
      {page_header(3, f'第 {n} 章　'+ch['classic']['workZh'].replace('&','、'))}
      <div class="heading"><h2>{esc(ch['title'])}</h2><aside>遮住中文，读搭配或例句，说出词义。</aside></div>
      <div class="term term-head"><span>单词与音标</span><span>本章词义</span><span>搭配与漫画原句</span><span>自测</span></div>
      <div class="terms">{''.join(rows)}</div>
      <div class="cluster">
         <h3>同一场景里的词</h3><div class="cluster-list">{''.join(cluster)}</div>
      </div>
      {page_footer(3,n,f'读本　第 {2*n+2}–{2*n+3} 页　　　常用短语　第 17 页　　　不规则动词　第 18–20 页')}
    </section>'''


def phrase_table(chunks: list[dict]) -> str:
    rows=''.join(f'''<div class="chunk"><b class="en">{esc(ck['phrase'])}</b><span>{esc(ck['zh'])}</span>
                        <span>{esc(ck['tip'])}</span><i class="check"></i></div>''' for ck in chunks)
    return f'''<section class="sheet vocab phrases" data-label="Phrases">
      {page_header(3, '常用短语')}
      <div class="heading"><h2>常用短语</h2><em class="en">Phrases</em><aside>共 {len(chunks)} 组</aside></div>
      <div class="chunk term-head"><span>短语</span><span>意思</span><span>用法</span><span>自测</span></div>
      <div class="terms">{rows}</div>
      {page_footer(3,17,'遮住左栏，根据中文提示写出完整的短语。')}
    </section>'''


def verb_reference() -> str:
    # Balance the long last group across pages while keeping the pattern groups together.
    groups = ((0,1,2),(3,4,5),(5,))
    pages = []
    total=sum(len(rows) for _,rows in SOUND_FAMILIES)
    for part, group in enumerate(groups):
        blocks=[]
        for i in group:
            title, verbs=SOUND_FAMILIES[i]
            if i==5:
                title+='（上）' if part==1 else '（下）'
                verbs=verbs[:11] if part==1 else verbs[11:]
            lines=''.join(f'''<div class="verb-row"><b class="en">{esc(base)}</b><span class="en">{esc(past)}</span>
                             <span class="en">{esc(pp)}</span><span>{esc(meaning)}</span></div>'''
                          for base,past,pp,meaning in verbs)
            blocks.append(f'<h3>第 {"一二三四五六"[i]} 组　{esc(title)}</h3>{lines}')
        footer=['先遮住中间两栏，说出过去式和过去分词。','比较每组动词中元音字母的变化。','任选一个动词，分别用一般过去时和现在完成时造句。'][part]
        pages.append(f'''<section class="sheet vocab verbs" data-label="Verbs-{part+1}">
           {page_header(3, f'不规则动词　 /　{part+1}')}
           <div class="heading"><h2>不规则动词</h2><em class="en">Irregular Verbs</em><aside>共 6 组，{total} 个动词</aside></div>
           <div class="verb-row term-head"><span>原形</span><span>过去式</span><span>过去分词</span><span>词义与提示</span></div>
           <div class="terms">{''.join(blocks)}</div>
           {page_footer(3,18+part,footer)}
        </section>''')
    return ''.join(pages)


def html_03_vocabulary(data:dict, lit:dict, moe_words:list[dict], gloss:dict) -> str:
    index=example_index(data,moe_words)
    words={k.lower():v for k,v in gloss.items()}
    units=''.join(vocab_page(c,index,words,lit['ipaDb']) for c in data['chapters'])
    return print_document(units+phrase_table(lit['chunks'])+verb_reference())


def build_start_html(data: dict) -> str:
    labels = (
        '分册说明和章节索引',
        '四格漫画、双语对白、语法和原著选读',
        '起始测试、分章练习、综合练习和错句改写',
        '单词与搭配、常用短语和不规则动词',
        '参考答案、逐题解析和口语示例',
    )
    editions = ''.join(
        f'<a class="edition" href="pdf/{slug}.pdf">'
        f'<span class="en">{i:02d}</span><span><b>{title}</b><small>{labels[i]}</small></span>'
        f'<span class="length">{pages} 页</span><span class="arrow" aria-hidden="true">↗</span></a>'
        for i, (slug, title, _, pages) in enumerate(VOLUMES)
    )
    template = START_TPL.read_text(encoding='utf-8')
    for token, content in [
        ('__COVER__', encode_webp(ASSETS_DIR / 'cover.jpg', 640, 86)),
        ('__EDITIONS__', editions),
        ('__CHAPTERS__', index_sections(data, 'web')),
    ]:
        assert template.count(token) == 1, f'Missing or duplicate slot {token}'
        template = template.replace(token, content)
    return licensed_html(template)


def bookmarks(data: dict, vol: int) -> list[tuple[str, int]]:
    """Contents labels and their 1-based printed page numbers."""
    if vol == 0:
        return [('分册说明', 1), ('章节索引', 2)]
    if vol == 4:
        return [('起始测试', 1)] + [
            (f'第 {n}、{n + 1} 章', (n + 1) // 2 + 1) for n in range(1, 17, 2)
        ] + [('综合练习', 10)]
    entries = []
    for ch in data['chapters']:
        n = ch['num']
        page = {1: 2 * n + 2, 2: n + 2, 3: n}[vol]
        entries.append((f'{n:02d}　{ch["title"]}', page))
    if vol == 1:
        return [('封面', 1), ('阅读方法', 2), ('目录', 3)] + entries + [('八种时态速查', 36)]
    if vol == 2:
        return [('起始测试', 1)] + entries + [
            ('综合练习　选择题', 19), ('综合练习　填空题', 20), ('错句改写', 21)]
    return entries + [('常用短语', 17)] + [
        (f'不规则动词　{n}', 17 + n) for n in range(1, 4)]


def finalize_pdf(data: dict, vol: int, job: dict, dest: Path) -> None:
    _, label, _, total = VOLUMES[vol]
    reader = PdfReader(ROOT / job['pdf'])
    if len(reader.pages) != total:
        raise ValueError(f'{label} produced {len(reader.pages)} pages, expected {total}')
    pdf = PdfWriter()
    for page in reader.pages:
        pdf.add_page(page)
    pdf.add_metadata({
        '/Title': f'漫画英语时态 · {vol:02d} {label}',
        '/Author': 'Upword',
        '/Subject': '英语时态、故事阅读与词汇练习',
    })
    for title, page in bookmarks(data, vol):
        pdf.add_outline_item(title=title, page_number=page-1)
    links = json.loads((ROOT / job['links']).read_text(encoding='utf-8'))
    for hit in links:
        page = hit['page']
        box = pdf.pages[page].mediabox
        size = [float(box.width), float(box.height)] * 2
        rect = tuple(a * b for a, b in zip(size, hit['rect'], strict=True))
        pdf.add_annotation(page, Link(rect=rect, target_page_index=hit['target']))
    if vol == 1:
        pdf.page_layout = '/TwoPageRight'
    pdf.write(dest)
    print(f'{dest.name} · {total} pages · {len(links)} internal links · {dest.stat().st_size / 1024:.0f} KB')


def main() -> None:
    def read(p: Path) -> str:
        return p.read_text(encoding='utf-8')

    data, lit, moe, gloss = [json.loads(read(p)) for p in (BOOK_JSON, LIT_JSON, NAT_JSON, GLOSS_JSON)]
    chars = ''.join(read(p) for p in (Path(__file__), Path(__file__).with_name('practice_data.py'),
                                     Path(__file__).with_name('timelines.py'), BOOK_JSON, LIT_JSON,
                                     GLOSS_JSON, PRINT_CSS))
    work = ROOT / 'tmp/pdfs'
    work.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=work) as staging:
        tmp = Path(staging)
        _STATIC_FONTS.update(prepare_static_fonts(chars, tmp / 'fonts'))
        jobs = []
        for i, html_source in enumerate((
            html_00_start_guide(data), html_01_storybook(data), html_02_workbook(data),
            html_03_vocabulary(data, lit, moe, gloss), html_04_answer_key(data)
        )):
            source = tmp / f'{i}.html'
            source.write_text(html_source, encoding='utf-8')
            jobs.append({'html': str(source.relative_to(ROOT)), 'pdf': str(tmp.relative_to(ROOT) / f'{i}.pdf'),
                         'links': str(tmp.relative_to(ROOT) / f'{i}.json'), 'pages': VOLUMES[i][3]})
        job_file = tmp / 'jobs.json'
        job_file.write_text(json.dumps(jobs), encoding='utf-8')
        subprocess.run(['node', str(ROOT / 'scripts/export_pdfs.cjs'), str(job_file)],
                       cwd=ROOT, check=True)
        for vol, job in enumerate(jobs):
            finalize_pdf(data, vol, job, tmp / f'{VOLUMES[vol][0]}.pdf')
        (tmp / OUT_START.name).write_text(build_start_html(data), encoding='utf-8')
        PDF_DIR.mkdir(exist_ok=True)
        for slug, *_ in VOLUMES:
            (tmp / f'{slug}.pdf').replace(PDF_DIR / f'{slug}.pdf')
        (tmp / OUT_START.name).replace(OUT_START)


if __name__ == '__main__':
    main()
