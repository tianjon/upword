"""Compact transcript of the auxiliary tables, printed pp. 128–137."""
from pathlib import Path
from collections import Counter
import json

supp=[]
def add(group,word,gloss,page,**extra):
    supp.append(dict(group=group,word=word,gloss=gloss,page=page,**extra))
def pairs(group,page,rows):
    for line in rows.strip().splitlines():
        if not line: continue
        word,gloss,*extra=line.split('|')
        add(group,word,gloss,page,**({'full':extra[0]} if extra else {}))

names='一 二 三 四 五 六 七 八 九 十 十一 十二 十三 十四 十五 十六 十七 十八 十九 二十 三十 四十 五十 六十 七十 八十 九十 一百 一千 一百万'.split()
card='one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million'.split()
ordinals='first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth thirtieth fortieth fiftieth sixtieth seventieth eightieth ninetieth hundredth'.split()
for i,w in enumerate(card):
    add('基数词',w,names[i],128 if i<10 else 129)
for i,w in enumerate(ordinals):
    add('序数词',w,'第'+names[i],128 if i<10 else 129)
for i,w in enumerate('January February March April May June July August September October November December'.split()):
    add('月份',w,names[i]+'月',130)
for i,w in enumerate('Monday Tuesday Wednesday Thursday Friday Saturday Sunday'.split()):
    add('星期',w,'星期'+'一二三四五六日'[i],130)
pairs('地理名称与相关词（举例）',130,"""
Africa|非洲
African|非洲人、非洲的
America|美国、美洲
American|美国人、美国的
Antarctica|南极洲
Asia|亚洲
Asian|亚洲人、亚洲的
Australia|澳大利亚
Australian|澳大利亚人、澳大利亚的
""")
pairs('地理名称与相关词（举例）',131,"""
Britain|英国
British|英国的、英国人
Canada|加拿大
Canadian|加拿大人、加拿大的
China|中国
Chinese|中国人、汉语、中国的
England|英格兰
English|英语、英格兰的
Europe|欧洲
European|欧洲人、欧洲的
France|法国
French|法语、法国的
Germany|德国
German|德国人、德语、德国的
India|印度
Indian|印度人、印度的
Italy|意大利
Italian|意大利人、意大利语、意大利的
Japan|日本
Japanese|日本人、日语、日本的
London|伦敦
New York|纽约
New Zealand|新西兰
New Zealander|新西兰人
Paris|巴黎
Russia|俄罗斯
Russian|俄罗斯人、俄语、俄罗斯的
Singapore|新加坡
Singaporean|新加坡人、新加坡的
South Africa|南非
South African|南非人、南非的
The Atlantic Ocean|大西洋
The Indian Ocean|印度洋
The Pacific Ocean|太平洋
The United Kingdom|英国|UK
The United States of America|美国|USA
""")
pairs('国家与组织缩写（举例）',132,"""
CPC|中国共产党|Communist Party of China
PLA|中国人民解放军|People's Liberation Army
PRC|中华人民共和国|People's Republic of China
UN|联合国|United Nations
UNESCO|联合国教科文组织|United Nations Educational, Scientific and Cultural Organization
WHO|世界卫生组织|World Health Organization
WTO|世界贸易组织|World Trade Organization
""")
pairs('节日（举例）',132,"""
Children's Day|儿童节
Double Ninth Festival|重阳节
Dragon Boat Festival|端午节
Labour Day|劳动节
Lantern Festival|元宵节
Mid-Autumn Festival|中秋节
National Day|国庆节
New Year's Day|元旦
PLA Day|建军节
Spring Festival|春节
Teachers' Day|教师节
Tomb-sweeping Day|清明节
Women's Day|妇女节
""")
pairs('地名景点（举例）',132,"""
Mount Huangshan|黄山
Mount Qomolangma|珠穆朗玛峰
Mount Taishan|泰山
The Changjiang River|长江|The Yangtze River
The Great Wall|长城
The Palace Museum|故宫博物院
The Yellow River|黄河
Tian'anmen Square|天安门广场
""")
pairs('文化专名（举例）',132,"""
Beijing opera|京剧|Peking opera
Beijing roast duck|北京烤鸭
hot pot|火锅
lunar calendar|农历
mooncake|月饼
paper-cut|剪纸作品
qipao|旗袍
Spring Festival couplets|春联
spring roll|春卷
The Silk Road|丝绸之路
Traditional Chinese Medicine|中医药|TCM
""")
def verbs(page,rows):
    for line in rows.strip().splitlines():
        word,past,participle,gloss=line.split()
        extra={'past':past.replace('/',' / '),'participle':participle.replace('/',' / ')}
        if word=='be':extra['full']='am, is, are'
        if word=='read':extra['note']='原形读 /riːd/，过去式和过去分词读 /red/。'
        add('不规则动词',word,gloss,page,**extra)

verbs(133,"""
awake awoke awoken 醒来
be was/were been 是、在
bear bore born/borne 生育、承受
beat beat beaten 敲打、打败
become became become 变成
begin began begun 开始
bleed bled bled 流血
blow blew blown 吹
break broke broken 打破
bring brought brought 带来
build built built 建造
burn burnt/burned burnt/burned 燃烧
buy bought bought 买
can could — 能、会
catch caught caught 接住、赶上
choose chose chosen 选择
come came come 来
cost cost cost 花费
cut cut cut 切、剪
deal dealt dealt 处理
dig dug dug 挖
do did done 做
""")
verbs(134,"""
draw drew drawn 画、拉
dream dreamt/dreamed dreamt/dreamed 做梦
drink drank drunk 喝
drive drove driven 驾驶
eat ate eaten 吃
fall fell fallen 落下
feed fed fed 喂养
feel felt felt 感觉
fight fought fought 争斗
find found found 找到
fly flew flown 飞
forget forgot forgotten 忘记
freeze froze frozen 结冰
get got got/gotten 得到
give gave given 给
go went gone 去
grow grew grown 生长
hang hung hung 悬挂
have had had 有
hear heard heard 听见
hide hid hidden 躲藏
hit hit hit 碰、击中
hold held held 握住、举行
hurt hurt hurt 使疼痛
""")
verbs(135,"""
keep kept kept 保持
know knew known 知道
lay laid laid 放置、下蛋
lead led led 带领
learn learnt/learned learnt/learned 学习
leave left left 离开
lend lent lent 借出
let let let 让
lie lay lain 躺
light lit/lighted lit/lighted 点亮
lose lost lost 丢失
make made made 制作
may might — 可能、可以
mean meant meant 意味着
meet met met 遇见
mistake mistook mistaken 误认
must must — 必须
pay paid paid 付钱
put put put 放
read read read 读
ride rode ridden 骑
ring rang rung 响、打电话
rise rose risen 升起
run ran run 跑
""")
verbs(136,"""
say said said 说
see saw seen 看见
sell sold sold 卖
send sent sent 寄、发送
set set set 放置、设置
shake shook shaken 摇动
shall should — 将、要
shine shone shone 发光
shoot shot shot 射门、拍摄
show showed shown 展示
shut shut shut 关闭
sing sang sung 唱
sit sat sat 坐
sleep slept slept 睡
smell smelt/smelled smelt/smelled 闻
speak spoke spoken 说话
speed sped/speeded sped/speeded 加速
spell spelt/spelled spelt/spelled 拼写
spend spent spent 花费、度过
spread spread spread 展开、传播
stand stood stood 站
steal stole stolen 偷
stick stuck stuck 粘贴
sweep swept swept 打扫
""")
verbs(137,"""
swim swam swum 游泳
take took taken 拿、带走
teach taught taught 教
tell told told 告诉
think thought thought 思考
throw threw thrown 扔
understand understood understood 理解
wake woke woken 醒来、叫醒
wear wore worn 穿戴
will would — 将、愿意
win won won 赢得
write wrote written 写
""")
if __name__=='__main__':
    print(Counter(r['group'] for r in supp),len(supp))
    print(Counter(r['page'] for r in supp))
    (Path(__file__).with_name('supplement.json')).write_text(json.dumps(supp,ensure_ascii=False,indent=2)+'\n')
