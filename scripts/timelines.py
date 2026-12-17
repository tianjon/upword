"""Time diagrams shared by the print and offline editions."""
from html import escape as esc


def timeline_svg(t: str) -> str:
    """A constant reference line for now, with chapter-specific events and spans."""
    now, ink, orange = 314, '#246657', '#a64f28'
    shapes = [f'''<path d="M14 35 H615 l-6 -4 M615 35 l-6 4" stroke="#708782" stroke-width="1.1" fill="none"/>
           <path d="M{now} 22 V43" stroke="#48625b" stroke-dasharray="2 2"/>
           <g fill="#4f6661" font-size="11"><text x="12" y="56">过去</text>
           <text x="{now}" y="56" text-anchor="middle">现在</text><text x="613" y="56" text-anchor="end">将来</text></g>''']

    def tag(x, label, color=ink):
        shapes.append(f'<text font-size="12" font-weight="700" x="{x}" y="15" text-anchor="middle" fill="{color}">{esc(label)}</text>')

    def dot(x, c=ink):
        shapes.append(f'<circle cx="{x}" cy="35" r="4.8" fill="{c}" stroke="white" stroke-width="1.2"/>')

    def span(x1,x2,c=ink,y=35):
        shapes.append(f'<path d="M{x1} {y}H{x2}" stroke="{c}" stroke-linecap="round" stroke-width="5"/>')

    def arc(x1,x2,color=ink):
        shapes.append(f'<path d="M{x1} 35 Q{(x1+x2)/2} 7 {x2} 35" fill="none" stroke="{color}" stroke-width="1.8" stroke-dasharray="4 3"/>')

    if t == 'habit':
        for x in range(74, 560, 80):
            dot(x)
        tag(now,'每天重复的习惯')
    elif t == 'truth':
        span(65,565)
        tag(now,'日常情况或普遍事实')
    elif t in ('stative','now-vs-habit'):
        span(260,368)
        dot(now,orange)
        tag(now,'此刻正在发生的动作')
    elif t in ('past','past_did'):
        dot(146)
        tag(146,'已经发生的事')
    elif t == 'past_interrupt':
        span(60,245)
        tag(118,'正坐在河边')
        tag(228,'白兔跑过',orange)
        dot(214,orange)
    elif t == 'past_parallel':
        span(49,209,ink,30)
        span(82,264,orange,40)
        tag(91,'列车驶过')
        tag(211,'孩子们挥手',orange)
    elif t == 'past_future':
        arc(85,233)
        dot(85)
        dot(233,orange)
        tag(85,'许下诺言')
        tag(233,'当时的将来',orange)
    elif t.startswith('future_'):
        start=403 if t=='future_clause' else now
        arc(start,548)
        dot(start)
        dot(548,orange)
        tag(start,{'future_will':'作出决定','future_going':'已有打算','future_clause':'条件成立'}[t])
        tag(548,'将来的事',orange)
    elif t=='perfect_duration':
        span(107,now)
        dot(107)
        dot(now,orange)
        tag(107,'since 起点')
        tag(205,'for 时长')
        tag(now,'持续至今',orange)
    elif t=='past_perfect_all':
        arc(78,226)
        dot(78)
        dot(226,orange)
        tag(78,'火车已开走')
        tag(226,'到达车站',orange)
    else:
        x=157
        if t=='past_vs_perfect':
            dot(61)
            tag(61,'过去时间')
            x=183
        arc(x,now,orange)
        dot(x,orange)
        dot(now,orange)
        tag(x,'过去的动作',orange)
        tag(now,'现在的结果',orange)
    return '<svg viewBox="0 0 628 61">' + ''.join(shapes) + '</svg>'
