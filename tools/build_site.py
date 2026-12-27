"""Build the review website (multi-page, self-contained HTML files) from the SW vault.
Usage (activate the Python environment in README.md first):
    python3 tools/build_site.py                 # writes the pages into this repo
    python3 tools/build_site.py --sw <SW vault> # if the vault is not at the default path
Reads output/概念筆記, output/福利法規/<國際公約|國內法律> and exams/papers in the SW vault,
and the exam-paper parser concept.py in <SW>/LLM/scripts.
Writes index.html (overview) and one page per subject (SUBJECTS below). Data is embedded; no other files.
Design lives in site_template.html (same folder); never edit the generated HTML by hand.
Moved here from SW/LLM/scripts on 2026-12-04 so that site-only changes touch this repo only (user 00:28).
Site memo and change log: Obsidian/Site/sw (memo-review-site.md, log-site.md).
"""
import os, re, sys, glob, json, html, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)   # social-work repo root: the pages are written here
def find_sw():
    # Explicit roots are authoritative. A typo must not select a different vault.
    if '--sw' in sys.argv:
        i = sys.argv.index('--sw')
        if i + 1 == len(sys.argv) or sys.argv[i + 1].startswith('--'):
            sys.exit('--sw requires a vault path')
        roots = [sys.argv[i + 1]]
        del sys.argv[i:i + 2]
    elif 'SW_VAULT' in os.environ:
        roots = [os.environ['SW_VAULT']]
    else:
        roots = ['~/Library/CloudStorage/OneDrive-montgomerycollege.edu/Obsidian/SW',
                 '~/mnt/SW']
    for root in roots:
        path = os.path.abspath(os.path.expanduser(root))
        if root and os.path.isfile(os.path.join(path, 'LLM', 'scripts', 'concept.py')):
            return path
    sys.exit(f'SW vault not found: {roots!r}. Check --sw or SW_VAULT.')

SW = find_sw()
sys.path.insert(0, os.path.join(SW, 'LLM', 'scripts'))
from concept import ROOT, papers as count_papers, answer_raw, tag, render_e, render_mc   # papers(): which questions count is decided only in concept.py
from extras import PAGE_OVERRIDE
from new_concepts import RESEARCH, RESIDUAL_OF

NOTES = os.path.join(SW, 'output', '概念筆記')
LAWS = os.path.join(SW, 'output', '福利法規')
TITLE = '社工登科'   # renamed from 歷年試題彙總 by user 2026-12-07 (before: 社工師歷屆試題複習, 2026-12-02 23:53); header shows a beta badge (BETA)
BETA = True
from sw_config import load
SUBJECTS = load("subjects").SUBJECTS
# group order in the menu (user 2026-12-02 17:38); add new 類別 here
# 類別 renamed and 主題 (formerly 國家政策) moved to its own menu section above 概念 (user 2026-12-02 22:13)
from new_concepts import CAT_ORDER as _CO   # 類別 order is defined once, in the SW vault (2026-12-05)
CAT_ORDER = _CO[:_CO.index('個案工作')] + ['社會工作方法'] + _CO[_CO.index('個案工作'):] + ['未分類']   # + the site's own groups
UNCLASSIFIED = '未分類'   # every question of a page that is in no concept or law note (user 2026-12-04 01:20)
THEME_ORDER = ['社會安全網', '長照十年計畫', '少子女化對策計畫']   # 主題: fixed order, shown on every page even at 0 (user 2026-12-03 23:19); 少子女化對策計畫 third (user 2026-12-04 22:59)
HIDE_THEMES = {'sw': ['少子女化對策計畫'], 'hbse': THEME_ORDER, 'research': THEME_ORDER}   # 主題 not shown on these pages (user 2026-12-11 00:32); a question
# of such a page that is only in hidden 主題 notes shows under 未分類, so nothing disappears
FIXED_ORDER = THEME_ORDER + ['嬰幼兒期', '兒童期', '青少年期', '成年期', '老年期']   # items listed in this order inside their group, not by count; 生命週期發展 by age (user 2026-12-04 02:09)
# Three social-work methods (user 2026-12-04 11:46). Obsidian keeps fine notes (團體工作 and 社區工作 are overview notes, their
# sub-notes in RESIDUAL_OF). SPLIT_PAGES show each method as its own group (overview note shown as ○○總論, first in the group);
# other pages show one group 社會工作方法 with one merged item per method (overview ∪ sub-notes, no duplicates).
# So 團體工作 (merged page) and 團體工作總論 (split page) have different counts on purpose.
METHOD_CAT = '社會工作方法'
METHOD_GROUPS = {'個案工作': ['個案工作', '個案管理'] + RESIDUAL_OF.get('個案工作', []), **{p: [p] + k for p, k in RESIDUAL_OF.items() if p != '個案工作'}}   # 個案工作 is also an overview note (2026-12-10)
SPLIT_PAGES = {'practice', 'sw'}   # 社工實務與直接服務, 社會工作概論: most method questions (2026-12-04: about 150 each)
OVERVIEW = '總論'
FIXED_ORDER += ['個案工作'] + [p + OVERVIEW for p in RESIDUAL_OF]   # overview first inside its group
# short names on the site; Obsidian keeps the full note name, shown on the site as an alias (user 2026-12-04 12:06)
SITE_NAME = {'婦女與家庭暴力社會工作': '婦女社會工作', '精神醫療與物質濫用社會工作': '心理衛生社會工作'}
# Subject page intro: a short plain description of what the page holds, its trends and common concepts; light on exam talk
# (user 2026-12-04 21:25). Written from the data on 2026-12-04 (115 has only part of the year); review when much new data comes in.
SUBJECT_INTRO = {   # paragraphs split by a blank line (\n\n); 社工實務 (21:36) and 社會工作概論 (21:57) written by the user; the others by Claude in the same register, each opening differently
    'practice': '本科收錄社會工作直接服務與社會工作實務的試題，為社工師與公職社工師重要科目。題目聚焦於案例、三大工作方法及倫理與價值，並結合社會安全網及長照十年計畫等政策。社區工作與個案工作一直是本科的熱門。近年來，出題方向有朝整合跨領域與個案管理，更強調社工如何在服務場域將理論應用於工作環境。',
    'policy':   '本科為核心考科之一，亦為社工師、公職社工師與社會行政重要科目，政策與法規兩類題目都收錄於此，部分考試科目名稱為社會政策及社會立法。政策題圍繞福利國家理論、福利輸送與社會安全制度；法規題占多數，以社會救助法、兒少權法、老人福利法、身權法與家暴法最常見。',
    'sw':       '社會工作概論是社會行政類科的基礎科目，由於社會行政不考直接服務，因此本科在社會行政的考試中會出現不少直接服務工作方法的題目。概論側重於社工發展史、價值與倫理、工作理論，以及兒童及青少年、醫務、心理衛生等實施領域。倫理守則、倫理兩難與私隱議題更是必考。近年來，災難社會工作的題目有增加的趨勢。',
    'hbse':     '本科主要出現在社工師考試，從生命週期的角度理解人的發展。嬰幼兒、兒童、青少年、成年到老年，各階段的發展任務與常見議題是出題重點，其中兒童期與老年期的題目最多；Erikson、Piaget、Kohlberg 與生態系統觀點則是常用的理論架構。',
    'research': '本科是最容易取得高分的科目，也是考生最容易在備考期間放棄的。從下方表格的考試趨勢可以發現每則概念的出現機率幾乎相等，意思是研究法不能漏掉任一個重點。題目依研究流程排列，從研究典範與倫理、概念化與測量，到抽樣、研究設計、資料蒐集與分析，最後是單案研究、方案評估與行動研究等社會工作應用。社工師測驗題重在辨認概念，歸納與演繹、抽樣方法、內外在效度與調查方式幾乎每年出現。',   # user's wording 2026-12-13 22:56
}
NO_LAW_PAGES = {'practice'}   # no 法規 groups on these pages; their questions are classified by practice concepts (user 2026-12-03 23:11)
NO_SRC = {**{sid: ['pub'] for sid in ('sw', 'hbse', 'research')}, 'hbse': ['pub', 'adm']}   # hbse also hides 社會行政 (user 2026-12-07);   # 題目來源 buttons hidden per page: 公職社工師 does not test these subjects (user 2026-12-04 00:19)
LAW_GROUPS = list(load('laws').FOLDER.values())
MERGE_CATS = {'sw': ('社會福利', {'福利輸送', '社會安全制度', '社會救助與脫貧'})}   # page -> (group, 類別 merged into it) (user 2026-12-12 00:45)
CAT_LABEL = {}   # (page id, 類別) -> group name shown on that page; empty = show 類別 as is
# Sidebar in learning order (社會工作概論 user 2026-12-13 22:47; 社工實務、人類行為 22:51): 主題｜概念｜領域｜法規,
# 領域 split into 人口群／實務場域, small groups shown inside related ones. Display only; vault classification unchanged.
FIELD_POP = ['兒童社會工作', '婦女社會工作', '老人社會工作', '身障社會工作', '家庭暴力與性別暴力', '原住民社會工作', '新住民社會工作', '性別認同與性取向', '遊民與居住']
FIELD_SETTING = ['醫務社會工作', '學校社會工作', '司法社會工作', '心理衛生社會工作', '職場社會工作', '災難社會工作', '長期照顧', '其他實務領域']
_HIST = ['社會工作定義與功能', '社會工作基礎', '社會工作者角色', '社會工作專業化', '英國發展史', '美國發展史', '德國社會政策發展史', '台灣發展史', '我國社會福利政策綱領', '社會工作教育']
_CASE = ['個案工作總論', '個案工作基礎', '實施過程與接案', '個案工作歷程與接案', '專業關係', '會談與訪視', '預估與評估工具', '個案預估與評估工具',
         '處遇計畫與資源連結', '處遇計畫與契約', '社會資源與轉介', '個案管理', '個案紀錄', '結案與追蹤']
_GROUP = ['團體工作總論', '團體類型', '團體籌備與方案設計', '團體發展階段', '團體動力', '團體領導', '團體領導與帶領技巧', '團體工作模式', '團體紀錄與成效評估']
_COMM = ['社區工作總論', '社區工作模式', '社區需求評估', '社區資源', '社區能力與社區意識', '社區組織與運作', '社區工作歷程與階段',
         '社區營造與福利社區化', '社區照顧', '社區產業與經濟發展', '資產為本社區發展']
_HBSE = ['生命歷程觀點', '精神分析理論', 'Erikson心理社會發展理論', 'Piaget認知發展理論', 'Vygotsky社會文化理論', 'Kohlberg道德發展理論', '依附理論', '社會學習理論',
         '智力理論', '家庭社會工作', '家庭生命週期', '家庭壓力與溝通', '親職教養風格', '繼親與混合家庭', '個案工作', '團體工作', '社區工作']
ITEM_ORDER = _HIST + _CASE + _GROUP + _COMM + _HBSE + FIELD_POP + FIELD_SETTING
# HBSE topic notes of 2026-12-14 (user 02:43): shown after the life stages, in life order
HBSE_TOPICS = ['情緒與氣質發展', '自我認同與自我概念', '性別角色發展', '愛情與親密關係', '貧窮與發展', '老化理論', '悲傷與失落']
# '政策理論' below is a display-group key only (labeled '社會福利與政策理論'), not an SW category.
THEORY_MERGE = {'社會政策分析': '政策理論', '福利國家理論': '政策理論', '意識形態與政策價值': '政策理論'}
PAGE_LAYOUT = {
    'sw': dict(field='領域', merge={'社會工作管理': '社會工作行政', '社會福利': '政策理論', **THEORY_MERGE},
               label={'政策理論': '社會福利與政策理論'},
               order=['主題', '發展史', '價值與倫理', '社會工作理論', '個案工作', '團體工作', '社區工作', '家庭社會工作',
                      '社會工作行政', '政策理論', '社會學理論', '心理學理論', '生命週期發展', '未分類', '人口群', '實務場域']),
    'practice': dict(field='社會工作實務領域', merge={}, label={},
               order=['主題', '社會工作基礎與發展史', '價值與倫理', '社會工作理論', '個案工作', '團體工作', '社區工作',
                      '家庭社會工作', '社會工作行政', '未分類', '人口群', '實務場域']),
    'hbse': dict(field='領域', merge={'社會救助與脫貧': '政策理論', '福利政策與服務': '政策理論', **THEORY_MERGE},
               label={'政策理論': '社會福利與政策理論'},
               order=['主題', '生命週期發展', '心理學理論', '社會學理論', '社會工作理論', '家庭社會工作', '社會工作方法',
                      '發展史', '價值與倫理', '政策理論', '研究設計與因果推論', '未分類', '人口群', '實務場域']),
}
def page_layout(items, cfg):
    for n in items:
        if n['cat'] == cfg['field']:
            n['sec'] = '領域'; n['cat'] = n['label'] = '實務場域' if n['name'] in FIELD_SETTING else '人口群'
            continue
        n['cat'] = cfg['merge'].get(n['cat'], n['cat'])
        n['label'] = cfg['label'].get(n['cat'], n['cat'])
TOP_N = 8   # items per list on the overview cards and in the overview table (user 2026-12-02 22:13)

def src_type(src):
    if '社工師第' in src: return 'sw'
    if '公職社工' in src: return 'pub'
    if '社會行政' in src: return 'adm'   # 社會行政 類科 (user 2026-12-02 22:13)
    return 'other'

def src_year(src):
    m = re.match(r'(\d{3})', src)
    return int(m.group(1)) if m else 0

def split_source(text):
    m = re.search(r'【([^】]*)】\s*$', text)
    return (text, '') if not m else (text[:m.start()].rstrip(), m.group(1))

def blocks(part):
    return [b.strip() for b in re.split(r'\n(?=\*\*\d+\.\*\* )', '\n' + part) if b.strip().startswith('**')]

def parse_qs(essay_part, mc_part, folder_of):
    essays, mcs = [], []
    for b in blocks(essay_part):
        stem, src = split_source(re.sub(r'^\*\*\d+\.\*\*\s*', '', b).rstrip())
        essays.append({'q': stem, 'src': src, 't': src_type(src), 'y': src_year(src), 's': folder_of(src)})
    for b in blocks(mc_part):
        lines = re.sub(r'^\*\*\d+\.\*\*\s*', '', b).split('\n')
        # A stem can start with an initial (e.g. A. Kadushin). The first
        # option follows the source tag, never the start of the stem.
        oi = next((i for i, l in enumerate(lines) if i and lines[i-1].rstrip().endswith('】') and re.match(r'^A\. ', l)), len(lines))
        stem, src = split_source('\n'.join(lines[:oi]).rstrip())
        opts = [l for l in lines[oi:] if re.match(r'^[A-D]\. ', l)]
        mcs.append({'q': stem, 'src': src, 't': src_type(src), 'y': src_year(src), 's': folder_of(src), 'opts': opts})
    return essays, mcs

def split_body(body):
    """'### 申論題 … --- ### 測驗題 …' -> (essay part, mc part)"""
    e, m = body.split('### 測驗題', 1)
    return e.split('### 申論題', 1)[1].rsplit('\n---', 1)[0], m

def parse_note(path, folder_of, sec, group=None):
    raw = open(path, encoding='utf-8').read()
    _, fm, body = raw.split('---\n', 2)
    aliases = re.findall(r'(?m)^  - (.+)$', fm)
    cat = group or re.search(r'(?m)^類別:\s*(.*)$', fm).group(1).strip()
    name = os.path.basename(path)[:-3]
    if re.search(r'(?m)^## ', body):          # 冷門法規.md: one ## section per law -> one item, no duplicates
        essays, mcs, seen = [], [], set()
        for part in re.split(r'(?m)^## .*$', body)[1:]:
            e, m = parse_qs(*split_body(part), folder_of)
            for x in e + m:
                k = (x['src'], 'opts' in x)
                if k in seen: continue
                seen.add(k); (mcs if 'opts' in x else essays).append(x)
        key = lambda x: (-x['y'],)
        essays.sort(key=key); mcs.sort(key=key)
    else:
        essays, mcs = parse_qs(*split_body(body), folder_of)
    return {'name': name, 'cat': cat, 'sec': sec, 'aliases': aliases, 'essays': essays, 'mcs': mcs}

def method_views(items):
    """-> (items for SPLIT_PAGES, items for the other pages), see METHOD_GROUPS."""
    member = {m: g for g, ms in METHOD_GROUPS.items() for m in ms}
    split, merge = [], []
    for it in items:
        g = member.get(it['name']) if it['sec'] == '概念' else None
        if not g:
            split.append(it); merge.append(it); continue
        split.append(dict(it, cat=g, name=it['name'] + (OVERVIEW if it['name'] in RESIDUAL_OF else '')))
    for g, ms in METHOD_GROUPS.items():
        mem = [it for it in items if it['sec'] == '概念' and it['name'] in ms]
        if not mem: continue
        E, M, seen = [], [], set()
        for it in mem:
            for x in it['essays'] + it['mcs']:
                k = (x['src'], 'opts' in x)
                if k in seen: continue
                seen.add(k); (M if 'opts' in x else E).append(x)
        E.sort(key=lambda x: -x['y']); M.sort(key=lambda x: -x['y'])
        al = []
        for it in mem:
            for a in ([it['name']] if it['name'] != g else []) + it['aliases']:
                if a not in al: al.append(a)
        merge.append({'name': g, 'cat': METHOD_CAT, 'sec': '概念', 'aliases': al, 'essays': E, 'mcs': M})
    return split, merge

TRENDS = os.path.join(SW, 'LLM', 'trend-index.md')   # 社會趨勢 cards on the home page (user 2026-12-04 14:25; rules: SW/LLM/rules/trends.md)
def read_trends(hitems):
    """Home-page 社會趨勢 cards (one slide per ### group) from the '## 網站卡片' section of trend-index.md (at most six approved cards per group).
    Line format: - 標題｜一句說明｜考點、考點 (note names). Each 考點 links to the policy page when it is there,
    otherwise to the first page that has it; unknown names are dropped."""
    s = open(TRENDS, encoding='utf-8').read()
    m = re.search(r'(?m)^## 網站卡片.*\n([\s\S]*?)(?=^## |\Z)', s)
    if not m: return None
    upd = re.search(r'更新：(\d{4})-(\d{2})-(\d{2})', m.group(1))
    groups = []   # one slide per '### 組名' (user 2026-12-04 14:30: 政策動向 / 修法動向; 6 slots each from 2026-12-05)
    for l in m.group(1).splitlines():
        if l.startswith('### '): groups.append({'label': l[4:].strip(), 'cards': []}); continue
        if not l.startswith('- '): continue
        if not groups: groups.append({'label': '', 'cards': []})
        cards = groups[-1]['cards']
        parts = [x.strip() for x in l[2:].split('｜')]
        if (re.match(r'^\[[^\]]*\]', parts[0]) or len(parts) != 3
                or not all(parts) or parts[0].startswith('候選')):
            raise ValueError(f"網站卡片僅接受已確認的標題、說明與考點，請先整理 {groups[-1]['label']} 的候選與勾選")
        title, desc = parts[:2]
        links = []
        for n in (re.split('[、,，]', parts[2]) if len(parts) > 2 else []):
            n = SITE_NAME.get(n.strip(), n.strip()); h = hitems.get(n)
            if not h or not h['cnt']: continue
            sid = 'policy' if 'policy' in h['cnt'] else next(i for i, _, _ in SUBJECTS if i in h['cnt'])
            links.append([n, sid])
        cards.append({'title': title, 'desc': desc, 'links': links})
    if len({g['label'] for g in groups}) != len(groups):
        raise ValueError('網站卡片分組重複，請先合併並確認替換項目')
    for g in groups:
        if len(g['cards']) > 6:
            raise ValueError(f"社會趨勢 {g['label']} 超過六張，請先確認替換項目")
    if not any(g['cards'] for g in groups): return None
    return {'updated': f'{upd.group(3)}-{upd.group(2)}-{upd.group(1)}' if upd else '', 'groups': groups}

def load_answers():
    """tag text -> answer line for MC questions with a checked answer (concept.answer_raw: answer md + original
    question PDF). Others get no 解答 button."""
    return {tag(q)[1:-1]: answer_raw(q) for _, qs in count_papers() for q in qs if answer_raw(q)}

# Practice menu is a projection of the notes, not a change to their identities.
PRACTICE_MIN = 5
PRACTICE_NAMES = {
    '社會工作定義與功能':'社會工作基礎',
    '個案工作總論':'個案工作基礎', '處遇計畫與資源連結':'處遇計畫與契約',
    '實施過程與接案':'個案工作歷程與接案', '預估與評估工具':'個案預估與評估工具',
    '團體領導':'團體領導與帶領技巧', '多元文化觀點':'多元文化與文化能力',
}
PRACTICE_CATS = {
    '發展史':'社會工作基礎與發展史',
    '社會工作理論':'社會工作理論','社會學理論':'社會工作理論',
    '領域':'社會工作實務領域','社會救助與脫貧':'社會工作實務領域','福利輸送':'社會工作行政',
}
PRACTICE_POOLS = {
    '心理社會與問題解決取向':['心理暨社會學派','問題解決學派','心理動力理論'],
    '批判與後現代取向':['基變社會工作與反壓迫','女性主義','後現代觀點','社會建構主義','焦點解決取向'],
    '認知與行為理論':['認知行為理論','行為制約'],
    '家庭社會工作':['家庭生命週期','繼親與混合家庭'],
    '倫理兩難與抉擇模式':['Loewenberg與Dolgoff倫理原則'],
    '社會工作基礎':['社會工作定義與功能','社會工作專業化'],
    '社會工作行政與管理':['社工督導','業務過失與責信','新公共管理與治理','非營利組織','民營化與契約委外','輸送體系與責信'],
}
PRACTICE_FALLBACK = {
    '社會工作理論':'其他社會工作理論','社會工作實務領域':'其他實務領域',
    '社區工作':'社區工作總論','個案工作':'個案工作基礎','團體工作':'團體工作總論',
    '價值與倫理':'社會工作價值與倫理','家庭社會工作':'家庭社會工作',
    '社會工作基礎與發展史':'社會工作基礎','社會工作行政':'社會工作行政與管理',
}
FIXED_ORDER.append('個案工作基礎')

def practice_menu(items):
    """Pool rare notes by distinct source before filtering. Return old bookmark targets too."""
    pools = {s:n for n, members in PRACTICE_POOLS.items() for s in members}
    def count(group):
        return len({q['src'] for it in group for k in ('essays','mcs') for q in it[k]})
    def category(it):
        if it['name']=='業務過失與責信' and count([it]) < PRACTICE_MIN:
            return '社會工作行政'
        return PRACTICE_CATS.get(it['cat'],it['cat'])
    bins = {}
    for it in items:
        name = it['name']
        target = PRACTICE_NAMES.get(name,name)
        if it['sec']=='概念' and name!=UNCLASSIFIED and count([it]) < PRACTICE_MIN:
            target = pools.get(name,PRACTICE_FALLBACK.get(category(it),UNCLASSIFIED))
        bins.setdefault(target,[]).append(it)
    for name, group in list(bins.items()):
        if name in THEME_ORDER or name==UNCLASSIFIED or count(group)>=PRACTICE_MIN:
            continue
        fallback = PRACTICE_FALLBACK.get(category(group[0]),UNCLASSIFIED)
        if fallback!=name:
            bins.setdefault(fallback,[]).extend(bins.pop(name))
    # If even a combined group is too small, keep uncovered questions accessible.
    overflow = []
    for name, group in list(bins.items()):
        if name not in THEME_ORDER and name!=UNCLASSIFIED and count(group)<PRACTICE_MIN:
            overflow.extend(bins.pop(name))
    covered = {q['src'] for name,grp in bins.items() if name!=UNCLASSIFIED
               for it in grp for k in ('essays','mcs') for q in it[k]}
    if overflow:
        bins.setdefault(UNCLASSIFIED,[]).extend(overflow)
    result, redirects = [], {}
    for name, group in bins.items():
        cat = UNCLASSIFIED if name==UNCLASSIFIED else category(group[0])
        row = dict(group[0],name=name,cat=cat,label=cat)
        row['aliases'] = list(dict.fromkeys(a for it in group for a in [it['name'],*it['aliases']] if a!=name))
        if name==UNCLASSIFIED:
            row['aliases']=[]
        for k in ('essays','mcs'):
            unique = {q['src']:q for it in group for q in it[k] if name!=UNCLASSIFIED or q['src'] not in covered}
            row[k]=sorted(unique.values(),key=lambda q:-q['y'])
        if not count([row]) and name not in THEME_ORDER:
            continue
        if name.startswith('其他'):
            row['noRank']=True
        if len(group)>1 or name!=group[0]['name']:
            row['other']={}
        for it in group:
            if name!=it['name']:
                redirects[it['name']]=name
        result.append(row)
    return result, redirects

NOTE_PAGES = {'research': '研究方法'}   # 筆記 sub-tab: study notes in <SW>/notes/<folder>/, one per concept (user 2026-12-13 21:04)
REFERENCE_HEADINGS = {
    '參考文獻', '參考資料', '參考書目', '引用文獻', '引用資料', '引用來源',
    '延伸閱讀', 'references', 'bibliography', 'further reading', 'works cited',
}
NOTE_HEADING = re.compile(r'^ {0,3}(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$')


def public_note_body(body):
    """Omit bibliography sections from public study notes, retaining later sections."""
    visible = []
    omit_level = 0
    fence = ''
    for line in body.splitlines():
        marker = re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$', line)
        if marker:
            run, rest = marker.groups()
            if not fence:
                fence = run
            elif run.startswith(fence) and not rest.strip():
                fence = ''
        heading = NOTE_HEADING.match(line) if not fence and not marker else None
        if heading:
            hashes, title = heading.groups()
            level = len(hashes)
            if omit_level and level <= omit_level:
                omit_level = 0
            if not omit_level and title.strip().rstrip('：:').casefold() in REFERENCE_HEADINGS:
                omit_level = level
        if not omit_level:
            visible.append(line)
    return '\n'.join(visible)


def load_notes(folder):
    """{concept name: HTML} from <SW>/notes/<folder>/*.md (frontmatter dropped)."""
    import markdown
    d = os.path.join(SW, 'notes', folder); out = {}
    for f in sorted(os.listdir(d)):
        if not f.endswith('.md'): continue
        body = open(os.path.join(d, f), encoding='utf-8').read()
        if body.startswith('---'): body = body.split('---', 2)[2]
        body, cards = add_exam_cards(public_note_body(body).strip(), f)
        html = markdown.markdown(body, extensions=['tables', 'fenced_code'])
        for k, c in enumerate(cards): html = html.replace(f'<p>NQCARD{k}</p>', c)
        out[f[:-3]] = html.replace('<table>', '<div class="tw"><table>').replace('</table>', '</table></div>')
    return out

# 考題說法: the full question, options and published answer shown above the analysis (user 2026-12-14 02:29).
# Notes keep only the reference, written as 「NNN 年社工師第 N 次第 N 題」; the question text comes from exams/papers.
NQREF = re.compile(r'(\d{3}) 年社工師第 ([12]) 次第 (\d+) 題')
_NQ = None
def note_question(y, s, n):
    global _NQ
    if _NQ is None:
        _NQ = {(q['y'], q['cls'], q['n']): q for _, qs in count_papers() for q in qs
               if q['folder'] == RESEARCH and q['sec'] == 'mc'}
    return _NQ.get((int(y), f'社工師第{s}次', int(n)))
def exam_card(q):
    import markdown
    L = q['lines']; oi = next((k for k, l in enumerate(L) if re.match(r'\(A\)', l)), len(L))
    stem = markdown.markdown(html.escape('\n'.join(L[:oi]).strip(), quote=False), extensions=['tables'])
    stem = stem.replace('<table>', '<div class="tw"><table>').replace('</table>', '</table></div>')
    a = answer_raw(q)
    ks = [a] if re.fullmatch(r'[A-D]', a) else [a[1]] if re.fullmatch(r'答[A-D]給分', a) else \
         [x for x in a.split(' ')[0].split('或') if re.fullmatch(r'[A-D]', x)] if '均給分' in a else []
    opt = {m.group(1): m.group(2).strip() for l in L[oi:] for m in [re.match(r'^\(([A-D])\)\s*(.*)', l)] if m}
    # stem and correct answer only, no option list (user 2026-12-14 02:33)
    if ks: ans = '<br>'.join(f'<b>{k}.</b> {html.escape(opt.get(k, ""))}' for k in ks)
    else: ans = f'<b>{html.escape(a)}</b>' if a else '公布答案未核對'
    fix = '' if re.fullmatch(r'[A-D]', a) or not a else '<span class="fix">（考選部更正答案）</span>'
    return (f'<div class="nq"><div class="nqsrc">{q["y"]} 年社工師第 {q["cls"][-2]} 次・第 {q["n"]} 題</div>'
            f'<div class="nqstem">{stem}</div><div class="nqans"><span class="nqlab">正確答案</span>{ans}{fix}</div></div>')
NQ_MAX = 2   # at most 2 question cards per 考題說法 block (user 2026-12-14 02:33)
def add_exam_cards(body, fname):
    """Put a card for each question cited in a 考題說法 blockquote just above that blockquote."""
    lines = body.split('\n'); res = []; cards = []; i = 0
    while i < len(lines):
        if not lines[i].startswith('>'): res.append(lines[i]); i += 1; continue
        j = i
        while j < len(lines) and lines[j].startswith('>'): j += 1
        group = lines[i:j]
        if '考題說法' in '\n'.join(group):
            seen = []
            for m in NQREF.finditer('\n'.join(group)):
                if m.groups() not in seen: seen.append(m.groups())
            found = []
            for r in seen:
                q = note_question(*r)
                if q: found.append(exam_card(q))
                else: print(f'warning: {fname}: {r[0]} 年社工師第 {r[1]} 次第 {r[2]} 題 not found in exams/papers')
            if found:
                cards.append('<div class="nqs">' + ''.join(found[:NQ_MAX]) + '</div>')
                if res and res[-1].strip(): res.append('')
                res += [f'NQCARD{len(cards)-1}', '']
        res += group; i = j
    return '\n'.join(res), cards
def attach_notes(items, notes):
    """Give each item its note; a pooled 其他<類別> item gets the notes of its member concepts, each under its name."""
    for it in items:
        if it['name'] in notes: it['note'] = notes[it['name']]; continue
        parts = [f'<h2 class="ntitle">{n}</h2>' + notes[n] for n in it.get('aliases', []) if n in notes]
        if parts: it['note'] = ''.join(parts)

RESEARCH_MIN = 5   # 研究法: notes under 5 questions are pooled as 其他<類別> (user 2026-12-12 23:16)
def research_menu(items):
    from new_concepts import RESEARCH_CATS
    bins, redirects = {}, {}
    for it in items:
        name = it['name']
        if it['cat'] in RESEARCH_CATS and len({q['src'] for key in ('essays','mcs') for q in it[key]}) < RESEARCH_MIN:
            name = '其他' + it['cat']
        bins.setdefault(name, []).append(it)
        if name != it['name']:
            redirects[it['name']] = name
    result = []
    for name, group in bins.items():
        row = dict(group[0], name=name)
        if name != group[0]['name'] or len(group) > 1:
            row['aliases'] = list(dict.fromkeys(a for it in group for a in [it['name'], *it['aliases']] if a != name))
            row['other'] = {}
            row['noRank'] = True
            for key in ('essays', 'mcs'):
                questions = {q['src']: q for it in group for q in it[key]}
                row[key] = sorted(questions.values(), key=lambda q: (-q['y'], q['src']))
        result.append(row)
    return result, redirects

def policy_menu(items):
    # Pool within categories only.
    from policy_builder import POLICY_LABELS, POLICY_MIN, POLICY_THEMES, policy_category
    bins, redirects = {}, {}
    for it in items:
        old = it['name']
        name = POLICY_LABELS.get(old, old)
        cat = policy_category(old, it['cat'])
        item = dict(it, cat=cat, label=cat)
        if old in POLICY_THEMES:
            item['sec'] = '主題'
        elif it['sec']=='概念' and old!=UNCLASSIFIED:
            if len({q['src'] for key in ('essays','mcs') for q in it[key]}) < POLICY_MIN:
                name = '其他' + cat
        bins.setdefault(name, []).append(item)
        if old!=name:
            redirects[old] = name
    result = []
    for name, group in bins.items():
        row = dict(group[0], name=name)
        if name!=group[0]['name'] or len(group)>1:
            row['aliases'] = list(dict.fromkeys(a for it in group for a in [it['name'],*it['aliases']] if a!=name))
            row['other'] = {}
        if name.startswith('其他'):
            row['noRank'] = True
            for key in ('essays','mcs'):
                questions = {q['src']:q for it in group for q in it[key]}
                row[key] = sorted(questions.values(), key=lambda q:(-q['y'], q['src']))
        result.append(row)
    return result, redirects

def main():
    try:
        import markdown
        markdown.Markdown(extensions=['tables', 'fenced_code'])
    except ImportError as exc:
        sys.exit(f'{sys.executable}: {exc}. Activate the environment in README.md.')
    for directory in [ROOT, NOTES, *(os.path.join(LAWS, g) for g in LAW_GROUPS),
                      *(os.path.join(SW, 'notes', f) for f in NOTE_PAGES.values())]:
        if not os.path.isdir(directory):
            sys.exit(f'Missing SW input directory: {directory}')
    if not os.path.isfile(TRENDS):
        sys.exit(f'Missing website trend source: {TRENDS}')
    out = sys.argv[1] if len(sys.argv) > 1 else REPO
    if out.endswith('.html'): out = os.path.dirname(out)
    os.makedirs(out, exist_ok=True)
    folder2id = {f: i for i, _, f in SUBJECTS if f}
    # every question in every paper: tag -> page id
    tag2id, allq, papers, byid = {}, [], [], {}
    for f, qs in count_papers():   # HOLD folders and pure 行政法 questions already removed (concept.py)
        sid = folder2id.get(os.path.basename(os.path.dirname(f)))
        if not sid: continue
        if qs:
            papers.append([sid, qs[0]['y'], src_type(qs[0]['cls'])])
        for q in qs:
            qsid = folder2id.get(PAGE_OVERRIDE.get(tag(q)), sid)   # PAGE_OVERRIDE: tag -> paper folder of the page to show it on
            tag2id[tag(q)] = qsid
            src = tag(q)[1:-1]
            allq.append([qsid, q['y'], src_type(src), 1 if q['sec'] == 'e' else 0])
            byid.setdefault(qsid, []).append(q)
    folder_of = lambda src: tag2id.get('【' + src + '】', '')
    items = [parse_note(p, folder_of, '概念') for p in glob.glob(os.path.join(NOTES, '*.md'))]
    # old or mixed subjects in the 政策及法規 folder (社會福利服務, 社會行政與社會工作): a question in a social-work 類別 note is
    # shown on 社會工作概論, in a policy 類別 note on 社福政策及法規 (user 2026-12-12 00:45)
    from new_concepts import SUBJECT_CATS, MIXED_SUBJECTS
    _pol = set(SUBJECT_CATS['政策及法規'])
    for it in items:
        if it['cat'] in _pol: continue
        for x in it['essays'] + it['mcs']:
            if x['s'] == 'policy' and any(m in x['src'] for m in MIXED_SUBJECTS): x['s'] = 'sw'
    for it in items:   # SITE_NAME: short display name, full name kept as the first alias
        if it['name'] in SITE_NAME:
            it['aliases'] = [it['name']] + it['aliases']; it['name'] = SITE_NAME[it['name']]
    for it in items:   # 主題 notes form their own menu section, listed without a group
        if it['cat'] == '主題': it['sec'] = '主題'
    for it in items:   # HIDE_THEMES: drop the hidden pages' questions from 主題 items (counts and links too)
        if it['sec'] == '主題':
            hide = {sid for sid, names in HIDE_THEMES.items() if it['name'] in names}
            it['essays'] = [x for x in it['essays'] if x['s'] not in hide]
            it['mcs'] = [x for x in it['mcs'] if x['s'] not in hide]
    for g in LAW_GROUPS:
        items += [parse_note(p, folder_of, '法規', g) for p in glob.glob(os.path.join(LAWS, g, '*.md'))]   # menu section 法規 (same length as 概念)
    for it in items:   # drop law-note questions of NO_LAW_PAGES subjects (pages and overview counts)
        if it['sec'] == '法規':
            it['essays'] = [x for x in it['essays'] if x['s'] not in NO_LAW_PAGES]
            it['mcs'] = [x for x in it['mcs'] if x['s'] not in NO_LAW_PAGES]
    years = sorted({q[1] for q in allq}, reverse=True)
    updated = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5))).strftime('%d-%m-%Y')
    subjects = [{'id': i, 'name': n, 'has': any(q[0] == i for q in allq)} for i, n, _ in SUBJECTS]
    def meta(it):   # per subject: [[year, type], ...] for counting on other pages
        o = {}
        for x in it['essays'] + it['mcs']:
            o.setdefault(x['s'], []).append([x['y'], x['t']])
        return o
    ANS = load_answers()   # 解答 button (answer stage 2, user 2026-12-05)
    common = {'title': TITLE, 'beta': BETA, 'subjects': subjects, 'years': years, 'updated': updated}
    # overview
    split_items, merge_items = method_views(items)
    method_names = {it['name'] for it in split_items + merge_items if it['cat'] in METHOD_GROUPS or it['cat'] == METHOD_CAT}
    same_mode = lambda a, b: (a in SPLIT_PAGES) == (b in SPLIT_PAGES)
    pages = {}
    hitems = {}
    report = []
    for sid, sname, folder in SUBJECTS:
        page_items = []
        for it in (split_items if sid in SPLIT_PAGES else merge_items):
            E = [x for x in it['essays'] if x['s'] == sid]; M = [x for x in it['mcs'] if x['s'] == sid]
            if it['cat'] == '主題' and it['name'] in HIDE_THEMES.get(sid, []): continue
            if not E and not M and it['cat'] != '主題': continue   # 主題 items always listed
            other = {k: v for k, v in meta(it).items() if k != sid and k and (it['name'] not in method_names or same_mode(k, sid))}   # method items link only to pages with the same name
            page_items.append({'name': it['name'], 'cat': it['cat'], 'label': CAT_LABEL.get((sid, it['cat']), it['cat']),
                               'sec': it['sec'], 'aliases': it['aliases'], 'other': other,
                               'essays': [{k: x[k] for k in ('q', 'src', 't', 'y')} for x in E],
                               'mcs': [{k: x[k] for k in ('q', 'src', 't', 'y', 'opts')} for x in M]})
        covered = {(x['src'], 'opts' in x) for n in page_items for x in n['essays'] + n['mcs']}
        rest = [q for q in byid.get(sid, []) if (tag(q)[1:-1], q['sec'] == 'mc') not in covered]
        if rest:   # 未分類: questions of this page in no note, newest first (same order as the notes)
            E = [q for q in rest if q['sec'] == 'e']; M = [q for q in rest if q['sec'] == 'mc']
            body = '### 申論題\n\n' + '\n\n'.join(render_e(i, q) for i, q in enumerate(E, 1)) + '\n\n---\n\n### 測驗題\n\n' + \
                   '\n\n'.join(render_mc(i, q) for i, q in enumerate(M, 1)) + '\n'
            e, m = parse_qs(*split_body(body), folder_of)
            e.sort(key=lambda x: -x['y']); m.sort(key=lambda x: -x['y'])
            page_items.append({'name': UNCLASSIFIED, 'cat': UNCLASSIFIED, 'label': UNCLASSIFIED, 'sec': '概念', 'aliases': [], 'other': {},
                               'essays': [{k: x[k] for k in ('q', 'src', 't', 'y')} for x in e],
                               'mcs': [{k: x[k] for k in ('q', 'src', 't', 'y', 'opts')} for x in m]})
        if sid=='policy':
            page_items, redirects = policy_menu(page_items)
        if sid=='practice':
            page_items, redirects = practice_menu(page_items)
        if sid=='research':
            page_items, redirects = research_menu(page_items)
        if sid in NOTE_PAGES:
            attach_notes(page_items, load_notes(NOTE_PAGES[sid]))
        if sid=='practice' and '成年期' not in {n['name'] for n in page_items} and any(n['name']=='家庭社會工作' for n in page_items):
            # The only former 成年期 case asks for a family assessment.
            redirects['成年期']='家庭社會工作'
        # Preserve existing home statistics for the other subjects, including
        # the fine-grained policy topics represented by 社會福利 on sw.html.
        for it in page_items:
            if it['name'] == UNCLASSIFIED or it.get('noRank'):
                continue
            counts = [[q['y'],q['t']] for q in it['essays']+it['mcs']]
            if counts:
                hitems.setdefault(it['name'],dict(name=it['name'],sec=it['sec'],cnt={}))['cnt'][sid]=counts
        if sid in MERGE_CATS:   # one plain group instead of the policy notes (社工概論 社會福利, user 2026-12-12 00:45)
            gname, gcats = MERGE_CATS[sid]
            grp = [n for n in page_items if n['cat'] in gcats]
            if grp:
                E = {x['src']: x for n in grp for x in n['essays']}; M = {x['src']: x for n in grp for x in n['mcs']}
                page_items = [n for n in page_items if n['cat'] not in gcats]
                page_items.append({'name': gname, 'cat': gname, 'label': gname, 'sec': '概念', 'aliases': [], 'other': {},
                                   'essays': sorted(E.values(), key=lambda x: -x['y']), 'mcs': sorted(M.values(), key=lambda x: -x['y'])})
        if sid in PAGE_LAYOUT:
            page_layout(page_items, PAGE_LAYOUT[sid])
        # 類別 order on a page: most questions first (user 2026-12-12 00:45); 主題 stays on top, 未分類 and laws last
        size = {}
        for n in page_items: size.setdefault(n['cat'], set()).update((x['src'], 'opts' in x) for x in n['essays'] + n['mcs'])
        body_cats = sorted((c for c in size if c not in ('主題', UNCLASSIFIED) and c not in LAW_GROUPS), key=lambda c: (-len(size[c]), c))
        order = ['主題'] + body_cats + [UNCLASSIFIED] + LAW_GROUPS
        if sid=='research':   # research-process order 01-12, not by size (user 2026-12-12 23:16)
            from new_concepts import RESEARCH_CATS
            order = ['主題'] + list(RESEARCH_CATS) + [UNCLASSIFIED] + LAW_GROUPS
        fixed = FIXED_ORDER
        if sid in PAGE_LAYOUT:   # learning order (社會工作概論 user 2026-12-13 22:47; 社工實務、人類行為 22:51)
            order = PAGE_LAYOUT[sid]['order'] + LAW_GROUPS
            fixed = ITEM_ORDER + FIXED_ORDER + HBSE_TOPICS
        if sid=='policy':
            from policy_builder import POLICY_ORDER, POLICY_THEMES, POLICY_LABELS
            order = POLICY_ORDER[:-2] + [UNCLASSIFIED] + POLICY_ORDER[-2:]
            fixed = [POLICY_LABELS.get(n,n) for n in POLICY_THEMES]
        page_items.sort(key=lambda n: (order.index(n['cat']) if n['cat'] in order else 99,
                                       fixed.index(n['name']) if n['name'] in fixed else (100 if n.get('noRank') else 99),
                                       -(len(n['essays']) + len(n['mcs'])), n['name']))
        cats = [c for c in order if any(n['cat'] == c for n in page_items)] + \
               sorted({n['cat'] for n in page_items} - set(order))
        data = dict(common, kind='subject', cur=sid, name=sname, cats=cats, items=page_items, hide=NO_SRC.get(sid, []), intro=SUBJECT_INTRO.get(sid, ''),
                    allq=[q for q in allq if q[0] == sid],
                    ans={x['src']: ANS[x['src']] for n in page_items for x in n['mcs'] if x['src'] in ANS})
        if sid=='policy':
            data['redirects']=redirects
            expected = {tag(q)[1:-1] for q in byid[sid]}
            shown = {q['src'] for it in page_items for q in it['essays']+it['mcs']}
            if shown != expected or data['ans'] != {k:ANS[k] for k in expected if k in ANS}:
                raise ValueError('policy menu changed question coverage or answers')
        if sid=='research':
            data['redirects']=redirects
        if sid=='practice':
            data['redirects']=redirects
            from practice_audit import validate_site
            validate_site(data)
            sources = {x['src'] for it in page_items for x in it['mcs']+it['essays']}
            if sources != {tag(q)[1:-1] for q in byid[sid]}:
                raise ValueError('practice question coverage mismatch')
            if data['ans']!={tag(q)[1:-1]:answer_raw(q) for q in byid[sid] if answer_raw(q)}:
                raise ValueError('practice quiz answer mismatch')
        if sid in MERGE_CATS:
            data['redirects']={it['name']:gname for it in grp if it['name']!=gname}
        # Preserve links when a standalone law drops below the filing threshold.
        names = {it['name'] for it in page_items}
        for item in page_items:
            if item['name'] == load('laws').RARE:
                for law in item['aliases']:
                    if law not in names:
                        data.setdefault('redirects', {}).setdefault(law, item['name'])
        if sid == 'policy':
            from policy_baseline import validate_site as validate_policy_site
            validate_policy_site(data)
        pages[sid]=data
        report.append(f'{sid}.html: {len(page_items)} items, {sum(len(n["essays"]) for n in page_items)} essay + '
                      f'{sum(len(n["mcs"]) for n in page_items)} MC entries')
    trends = read_trends(hitems)  # Validate before writing any page.
    # Retain cross-subject links only when the target still exists.
    visible = {sid:{it['name'] for it in data['items']} for sid,data in pages.items()}
    for sid,data in pages.items():
        for it in data['items']:
            it['other'] = {k:v for k,v in it['other'].items() if it['name'] in visible.get(k,set())}
        write(out,sid+'.html',data['name']+'｜'+TITLE,data)
    home = dict(common, kind='home', allq=allq, papers=papers, items=list(hitems.values()), trends=trends)
    write(out, 'index.html', TITLE, home)
    write(out, 'about.html', '關於｜' + TITLE, dict(common, kind='about'))   # 更新／排期 removed (user 2026-12-13 22:28)
    for pid, ptitle in (('privacy', '隱私聲明'), ('copyright', '版權聲明'), ('disclaimer', '免責聲明')):   # own pages, footer links (user 2026-12-13 22:28)
        write(out, pid + '.html', ptitle + '｜' + TITLE, dict(common, kind='legal', page=pid))
    write(out, 'law.html', '行政法｜' + TITLE, dict(common, kind='law'))   # coming soon; later the separate 行政法 site
    print(f'index.html: {len(allq)} questions, {len(papers)} papers, {len(items)} items; updated {updated}')
    print(f'answers: {len(ANS)} MC questions have a 解答 button')
    print('\n'.join(report))

def write(out, name, title, data):
    js = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    research = data.get('cur') == 'research'
    template = TEMPLATE if research else re.sub(
        r'/\* research-only \*/.*?/\* end-research \*/\n', '', TEMPLATE, flags=re.S)
    template = template.replace('__STEM_HTML__', 'researchStem' if research else 'esc')
    page = template.replace('__PAGETITLE__', html.escape(title)).replace('__DATA__', js)
    open(os.path.join(out, name), 'w', encoding='utf-8').write(page)

# Page design (HTML, CSS, JS) lives in site_template.html next to this script.
# For UI changes, edit that file only; this script fills in __PAGETITLE__, __DATA__, __TOPN__, __HALF__.
TEMPLATE = open(os.path.join(HERE, 'site_template.html'),
                encoding='utf-8').read().replace('__TOPN__', str(TOP_N)).replace('__HALF__', str(TOP_N // 2))

if __name__ == '__main__':
    main()
