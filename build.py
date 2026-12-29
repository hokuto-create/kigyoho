import csv, datetime, html, json, re, subprocess, pathlib, shutil, hashlib, hmac, base64, os, unicodedata, functools

BASE = pathlib.Path(__file__).parent
PDF_DIR = BASE / "pdf"
FONT = "Noto Sans CJK JP"

# 問題集。tab が同じものは、入口ページの1つのタブ（科目）にまとめる（タブの id は、端末に保存する「選んでいる科目」に使う）。
# ファイル名・同期の保存先は、一度決めたら変えない（記録を引き継ぐため）。
#   csv＝問題データ、page＝問題集のページ、counts＝入口ページの問題数、pdf＝PDF のファイル名の頭（None＝PDF を作らない）
#   ls＝この端末の保存（localStorage）のキーの頭、cloud＝□の記録の同期の保存先、backup＝日付ごとのバックアップのキーの頭
#   set＝問題集の名前（なければ web確認問題）、set_en＝その英字の飾り（なければ Web Review）、short＝短い名前（回のカード・出典）
#   lock＝中身を鍵付きにする（元データは private のリポジトリ DATA に置き、サイトには暗号にしたものだけを載せる。問題の ID は n:No）
#   role＝book（配られた問題集。問題文と答えをそのまま）／yoten（短答要点問題集。同じ科目の book の問題を全部解けるように作る）
#   archive＝前に使っていた問題集。タブには出さず、その科目の部分のいちばん下に小さく出すだけ（ページ・PDF・記録はそのまま）
SUBJECTS = [
    # 財務会計論（理論。2026-12-29 から）：配られた短答問題集と、それを解くための短答要点問題集（要点問題集が一番上）
    {"id": "fin-yoten", "tab": "fin", "name": "財務会計論", "en": "Financial Accounting", "set": "短答要点問題集", "set_en": "Key Points",
     "short": "要点", "role": "yoten", "lock": True, "csv": "fin_yoten.csv", "page": "fin_yoten.html", "counts": "fin_yoten_counts.json",
     "pdf": None, "ls": "kigyoho-fin-yoten", "cloud": "kigyoho:fin-yoten-marks", "backup": "kigyoho-fin-yoten-backup"},
    {"id": "fin-tanto", "tab": "fin", "name": "財務会計論", "en": "Financial Accounting", "set": "短答問題集", "set_en": "Short-Answer Practice",
     "short": "短答", "role": "book", "lock": True, "csv": "fin_tanto.csv", "page": "fin_tanto.html", "counts": "fin_tanto_counts.json",
     "pdf": None, "ls": "kigyoho-fin-tanto", "cloud": "kigyoho:fin-tanto-marks", "backup": "kigyoho-fin-tanto-backup"},
    {"id": "mgmt", "tab": "mgmt", "name": "管理会計論", "en": "Management Accounting", "csv": "mgmt_questions.csv", "page": "mgmt.html",
     "counts": "mgmt_counts.json", "pdf": "管理会計論", "ls": "kigyoho-mgmt", "cloud": "kigyoho:mgmt-marks",
     "backup": "kigyoho-mgmt-backup"},
    # 企業法（2026-11-30 から）：配られた短答対策問題集を基本にして、それを解くための短答要点問題集を作る（要点問題集が一番上）
    {"id": "law-yoten", "tab": "law", "name": "企業法", "en": "Corporate Law", "set": "短答要点問題集", "set_en": "Key Points",
     "short": "要点", "role": "yoten", "lock": True, "csv": "law_yoten.csv", "page": "law_yoten.html", "counts": "law_yoten_counts.json",
     "pdf": None, "ls": "kigyoho-law-yoten", "cloud": "kigyoho:law-yoten-marks", "backup": "kigyoho-law-yoten-backup"},
    {"id": "law-tanto", "tab": "law", "name": "企業法", "en": "Corporate Law", "set": "短答対策問題集", "set_en": "Short-Answer Practice",
     "short": "短答", "role": "book", "lock": True, "csv": "law_tanto.csv", "page": "law_tanto.html", "counts": "law_tanto_counts.json",
     "pdf": None, "ls": "kigyoho-law-tanto", "cloud": "kigyoho:law-tanto-marks", "backup": "kigyoho-law-tanto-backup"},
    # 企業法のこれまでの一問一答（web確認問題 第1〜3回）。最初からある問題集なので、ファイル名・保存先は最初のまま
    {"id": "law-qa", "tab": "law", "archive": True, "name": "企業法", "en": "Corporate Law", "csv": "questions.csv", "page": "toc.html",
     "counts": "counts.json", "pdf": "企業法", "ls": "kigyoho", "cloud": "kigyoho:marks", "backup": "kigyoho-backup"},
    # 監査論（2026-11-30 から）：配られた確認問題集・短答対策問題集と、それを解くための短答要点問題集（要点問題集が一番上）
    {"id": "audit-yoten", "tab": "audit", "name": "監査論", "en": "Auditing", "set": "短答要点問題集", "set_en": "Key Points",
     "short": "要点", "role": "yoten", "lock": True, "csv": "audit_yoten.csv", "page": "audit_yoten.html", "counts": "audit_yoten_counts.json",
     "pdf": None, "ls": "kigyoho-audit-yoten", "cloud": "kigyoho:audit-yoten-marks", "backup": "kigyoho-audit-yoten-backup"},
    {"id": "audit-kakunin", "tab": "audit", "name": "監査論", "en": "Auditing", "set": "確認問題集", "set_en": "Review Questions",
     "short": "確認", "role": "book", "lock": True, "csv": "audit_kakunin.csv", "page": "audit_kakunin.html",
     "counts": "audit_kakunin_counts.json", "pdf": None, "ls": "kigyoho-audit-kakunin", "cloud": "kigyoho:audit-kakunin-marks",
     "backup": "kigyoho-audit-kakunin-backup"},
    {"id": "audit-tanto", "tab": "audit", "name": "監査論", "en": "Auditing", "set": "短答対策問題集", "set_en": "Short-Answer Practice",
     "short": "短答", "role": "book", "lock": True, "csv": "audit_tanto.csv", "page": "audit_tanto.html", "counts": "audit_tanto_counts.json",
     "pdf": None, "ls": "kigyoho-audit-tanto", "cloud": "kigyoho:audit-tanto-marks", "backup": "kigyoho-audit-tanto-backup"},
    # 監査論のこれまでの web確認問題（入門 第1回）。ファイル名・保存先は最初のまま
    {"id": "audit-qa", "tab": "audit", "archive": True, "name": "監査論", "en": "Auditing", "csv": "audit_questions.csv",
     "page": "audit.html", "counts": "audit_counts.json", "pdf": "監査論", "ls": "kigyoho-audit", "cloud": "kigyoho:audit-marks",
     "backup": "kigyoho-audit-backup"},
]
TABS = list(dict.fromkeys(x["tab"] for x in SUBJECTS))  # 入口ページのタブ（科目）の順
DEFAULT_SUB = "law"  # 科目をまだ選んだことのない端末で最初に出すタブ

# 鍵付き（lock）の問題集の元データ（private のリポジトリ）。合言葉は DATA/site_key.txt（公開のリポジトリには置かない）
def data_dir():
    """元データ（private のリポジトリ CPA-exam。企業法・監査論など全科目の分）の場所。環境変数 KIGYOHO_DATA があればそこ。
    なければ kigyoho の隣の CPA-exam（clone したフォルダの名前が cpa-exam のように小文字でもよい）"""
    if os.environ.get("KIGYOHO_DATA"):
        return pathlib.Path(os.environ["KIGYOHO_DATA"])
    near = [d for d in BASE.parent.iterdir() if d.is_dir() and d.name.lower() == "cpa-exam"] if BASE.parent.exists() else []
    return near[0] if near else BASE.parent / "CPA-exam"


DATA = data_dir()
LOCK_DIR = BASE / "lock"  # 暗号にした中身。公開してよいもの（暗号・回の名前・問題数・ID の短い印）だけを置く
LOCK_SALT, LOCK_ITER = "kigyoho:site-key:v1", 600000  # 合言葉から鍵を作るとき（PBKDF2-SHA256）。変えると全端末で入れ直しになる


def tab_sets(tab, archive=False):
    """そのタブ（科目）の問題集（archive=True なら前に使っていた問題集）"""
    return [x for x in SUBJECTS if x["tab"] == tab and bool(x.get("archive")) == archive]


def set_name(sub):
    """問題集の名前（web確認問題・短答対策問題集など）"""
    return sub.get("set", "web確認問題")


def set_html(sub):
    """問題集の名前の飾り付き（web確認問題は「web」を英字の斜体に）"""
    n = set_name(sub)
    return "<em>web</em>確認問題" if n == "web確認問題" else html.escape(n)


def csv_path(sub):
    """問題データの場所（鍵付きの問題集は private のリポジトリ）"""
    return (DATA if sub.get("lock") else BASE) / sub["csv"]


def qid(sub, q):
    """問題の ID（記録のキー）。ふつうは q:問題文。鍵付きの問題集は n:ID（問題文を記録のキーに出さないため）。
    ID は id 列、なければ No（要点問題集は No を上から順に振り直すので、記録のキーは id 列に持つ）"""
    return "n:" + (q.get("id") or q["no"]) if sub.get("lock") else "q:" + q["q"]


def qhtml(q):
    """問題文の HTML（改行の <br> だけ使える）"""
    return html.escape(q).replace("&lt;br&gt;", "<br>")



def load(sub):
    """CSV を授業（lesson 行）ごとに分ける。戻り値は [(授業名, 行のリスト), ...]"""
    lessons = []
    h1 = h2 = None  # 授業をまたいで続く編・章の見出し
    if not csv_path(sub).exists():
        return lessons
    with open(csv_path(sub), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            t = r["type"]
            if t == "lesson":
                lessons.append((r["question"], []))
                continue
            if not lessons:
                raise SystemExit(f"エラー: {sub['csv']} の先頭に lesson 行（例: lesson,,,第1回,）が必要です")
            rows = lessons[-1][1]
            if t == "h1":
                h1, h2 = r["question"], None
                rows.append(("h1", h1))
            elif t == "h2":
                h2 = r["question"]
                rows.append(("h2", h2))
            elif t == "h3":
                continue  # 節の見出しは web確認問題だけに出す（PDF には載せない）
            else:
                # 授業が編・章の途中から始まるときは、見出しを繰り返して載せる
                if not rows:
                    if h1: rows.append(("h1", h1))
                    if h2: rows.append(("h2", h2))
                rows.append((r["no"], r["page"], r["question"], r["answer"], (r.get("level") or "").strip() == "上",
                             (r.get("hint") or "").strip()))
    for _, rows in lessons:
        # 回の末尾に問題のない見出しが残っていたら外す（次の回の頭に繰り返して載る）
        while rows and rows[-1][0] in ("h1", "h2"):
            rows.pop()
    return lessons


# ---------- PDF（回ごと。iPad のノートアプリに読み込み、Apple Pencil で書き込む用） ----------
# 見た目はサイトと同じ（生成りの紙・紺の表紙と § の透かし・金のアクセント・明朝の見出し）。
# 書き込みやすいように、問題の行は白に近い紙（--card）、答えは薄い生成り＋左に細い赤の線、□は白。
# 色はすべて不透明にする（rgba・transparent・透明のグラデーションを使わない）。半透明の重なりがあると
# iPad のビューアで拡大したときに描き直しが追いつかず、ぼやけたままになる。マーカーも inset の影で描く。
# フォントはサイトと同じ Google Fonts（Shippori Mincho・Cormorant Garamond）を印刷のときに読み込む。
PDF_FONTS = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho:wght@500;700'
             '&family=Cormorant+Garamond:ital,wght@0,500;0,600;1,500&display=swap">')

CSS = """
:root { --serif: "Shippori Mincho", "Noto Serif CJK JP", serif; --en: "Cormorant Garamond", "Noto Serif CJK JP", serif;
  --sans: "Noto Sans CJK JP", sans-serif; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; font-variant-numeric: lining-nums; }
body { margin: 0; font-family: var(--serif); font-weight: 500; font-size: 10.5pt; color: #1d2943; }
/* 表紙（1ページ目の上。紺の帯・右上に § の透かし・下端に金の細線） */
.cv { position: relative; overflow: hidden; display: flex; align-items: flex-end; justify-content: space-between; gap: 6mm;
  padding: 5.5mm 7mm 6mm; border-radius: 4mm; color: #f6efdf;
  background: radial-gradient(130% 150% at 100% 0%, #314578 0%, #24315b 30%, #1a2546 60%, #131b35 100%); }
.cv::after { content: "§"; position: absolute; right: -3mm; top: -17mm; font-family: var(--en); font-size: 118pt; line-height: 1;
  color: #2e3653; }
.cv::before { content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: .35mm;
  background: linear-gradient(90deg, #182141, #d5ba86 50%, #182141); }
.cv > div { position: relative; z-index: 1; }
.eb { font-family: var(--en); font-style: italic; font-weight: 500; font-size: 10.5pt; letter-spacing: .14em; color: #dcc08a; }
.ttl { margin: 1.2mm 0 1mm; font-size: 19pt; font-weight: 700; letter-spacing: .06em; line-height: 1.3; color: #f8f2e4; }
.ttl em { font-family: var(--en); font-style: italic; font-weight: 500; font-size: 1.15em; letter-spacing: 0; margin-right: .06em;
  color: #dcc08a; }
.lead { font-family: var(--sans); font-size: 7.5pt; letter-spacing: .24em; color: #c6c3bd; }
.cvr { display: flex; align-items: center; gap: 4mm; }
.cvr .ln { font-family: var(--en); font-weight: 600; font-size: 30pt; line-height: 1; color: #dcc08a;
  padding-right: 4mm; border-right: .3mm solid #736c66; }
.cvr .lname { display: block; font-size: 14pt; font-weight: 700; letter-spacing: .06em; color: #f8f2e4; white-space: nowrap; }
.cvr .n { display: block; margin-top: .6mm; font-family: var(--sans); font-size: 8pt; color: #cfcbc3; }
.sub { margin: 3mm 1mm 3.5mm; font-family: var(--sans); font-size: 8pt; color: #6b7080; }
/* 表（列：チェック□□□・No・頁・問題・答え） */
table { width: 100%; border-collapse: separate; border-spacing: 0; table-layout: fixed; }
thead th { background: #1b2644; color: #f6efdf; font-family: var(--sans); font-weight: 500; font-size: 8pt; letter-spacing: .14em;
  padding: 2mm 1.5mm; border-bottom: .5mm solid #dcc08a; }
thead th:first-child { border-top-left-radius: 2mm; }
thead th:last-child { border-top-right-radius: 2mm; }
td { background: #fffdf9; border-bottom: .3mm solid #e9e2d4; padding: 2.4mm 1.8mm; vertical-align: top; }
/* セルの間に細い隙間（紙の色の線）が見えないように、右隣へ同じ色を少しはみ出させる */
thead th:not(:last-child) { box-shadow: .3mm 0 0 #1b2644; }
td:not(:last-child) { box-shadow: .3mm 0 0 #fffdf9; }
td:first-child { border-left: .3mm solid #e9e2d4; }
td:last-child { border-right: .3mm solid #e9e2d4; }
tr { break-inside: avoid; }
/* 見出しと直後の問題を同じ tbody にまとめ、見出しだけがページ末尾に残らないようにする */
tbody.keep { break-inside: avoid; }
td.chk { text-align: center; white-space: nowrap; padding-top: 2.7mm; }
.box { display: inline-block; width: 4.2mm; height: 4.2mm; box-sizing: border-box; border: .35mm solid #bdb5a6;
  border-radius: 1mm; background: #fff; margin: 0 .45mm; }
td.no { text-align: center; white-space: nowrap; font-family: var(--en); font-weight: 600; font-size: 13pt; line-height: 1.15;
  color: #1b2644; }
td.no .adv { display: block; margin-top: 1.2mm; }
.adv { display: inline-block; white-space: nowrap; }
.adv span { display: inline-block; width: 3.8mm; height: 3.8mm; line-height: 3.8mm; border-radius: 50%; background: #1b2644;
  color: #f6efdf; font-family: var(--sans); font-size: 6.6pt; font-weight: 700; text-align: center; margin: 0 .15mm; }
td.pg { font-family: var(--en); font-weight: 500; font-size: 9.5pt; color: #6b7080; white-space: nowrap; padding-top: 2.8mm; }
td.q { font-weight: 700; line-height: 1.7; letter-spacing: .02em; }
td.ans { background: #fbf6ef; border-left: .5mm solid #dea8a0; color: #b3332a; height: 13mm;
  font-size: 9pt; line-height: 1.75; letter-spacing: .01em; }
td.ans b { color: #8e1f17; font-weight: 700; box-shadow: inset 0 -.42em 0 #f7e3b7; }
/* 答えの中の図（テキストの図・表を表の形で描く。th＝見出しのセル、.x＝枠のない空き、.a＝矢印。色は不透明） */
td.ans table.fig { width: 100%; border-collapse: collapse; table-layout: fixed; margin: 1.2mm 0 1.4mm; }
td.ans table.fig td, td.ans table.fig th { background: #fffdfa; border: .25mm solid #e2c2ba; box-shadow: none; padding: .8mm .9mm;
  text-align: center; vertical-align: middle; font-size: 7.4pt; line-height: 1.45; font-weight: 400; letter-spacing: 0; color: #b3332a; }
td.ans table.fig th { background: #f6e7e2; font-weight: 700; color: #8e1f17; }
td.ans table.fig td.x, td.ans table.fig td.a { background: #fbf6ef; border: none; }
/* ヒント（穴埋め。問題と答えの間の列。右を隠して解き、出てこないときだけ見る）：紺の字・薄い生成り・左に金の線。空欄は濃い金 */
td.hint { background: #faf6ec; border-left: .5mm solid #d5ba86; color: #1d2943; font-size: 9pt; line-height: 1.75; letter-spacing: .01em; }
/* 空欄は1本の金の下線にする（明朝の＿は切れて見えるので、字は地の色にして隠し、幅だけ使う。行末で割れない） */
td.hint .bl { display: inline-block; margin: 0 .3mm; padding: 0 .5mm; line-height: 1.15; color: #faf6ec;
  border-bottom: .3mm solid #7d5f30; white-space: nowrap; }
/* 編・章（番号は濃い金）と節 */
tr.h1 td { padding: 4.2mm 2.5mm 2.2mm; font-size: 12.5pt; font-weight: 700; letter-spacing: .05em; color: #1d2943;
  border-bottom: .5mm solid #dcc08a; }
tr.h1 .tn { color: #7d5f30; }
tr.h2 td { padding: 3.2mm 2.5mm 1.8mm; font-size: 10.5pt; font-weight: 700; letter-spacing: .04em; color: #1b2644; }
tr.h2 td::before { content: ""; display: inline-block; width: 1mm; height: 3.6mm; margin-right: 2mm; border-radius: .5mm;
  background: #c8a465; vertical-align: -.6mm; }
"""


ADV_MARK = '<span class="adv"><span>上</span><span>級</span></span>'


def lesson_html(name):
    """回の名前（入口ページのカード）。「入門 第1回」は「第1回」の途中で折り返さず、空白のところで改行する"""
    return " ".join(f'<span class="lw">{html.escape(w)}</span>' for w in name.split())


def lesson_no(name):
    """「第3回」→ 03（入口ページ・PDF の表紙の金の数字）"""
    num = re.search(r"\d+", name)
    return f"{int(num.group()):02d}" if num else "·"


def css_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def hint_html(h, answers=None):
    """ヒント（穴埋め）の HTML。空欄（＿＿）を span.bl で包み、1本の金の下線で描く（web確認問題と PDF で共通）。
    answers＝空欄ごとの答え（web確認問題だけ。PDF には入れない）。答えのある空欄（span.bl.ba）は、＿＿ の代わりに答えの字を
    見えない色で入れて、空欄の長さを答えの長さに揃える（答えを出しても大きさが変わらない）。1文字目（「1文字目」で見せる字）は span.f"""
    it = iter(answers or [])

    def blank(m):
        a = next(it, "")
        if not a:
            return f'<span class="bl">{m.group()}</span>'
        f, rest = blank_split(a)
        return f'<span class="bl ba"><span class="f">{html.escape(f)}</span>{html.escape(rest)}</span>'
    return re.sub(r"＿+", blank, h)


# ---------- ヒントの空欄の1文字目（web確認問題の「1文字目」） ----------
# 空欄（＿＿）が答えのどこに当たるかを、ヒントの文と答えの文を照らし合わせて求める（CSV には書かない）。
# ヒントは答えの太字を ＿＿ にして、太字のない文を省いたもの（文の途中を省くところは …）なので、
# 「。」の後・改行・… では答えを飛ばしてよいことにして、空欄の前後の文が答えのとおりに並ぶ当てはめを探す。
# 当てはめ方が何通りもあるときは、空欄がちょうど太字に重なるものを採る。
# ヒントの文を言い換えた・省いた（ほかの空欄の答えが見えないように「これ」にした、など）ときは、
# 空欄のすぐ前後の字が合うところで当てはめる（ゆるい当てはめ。合わない字がいちばん少ないものを採る）
FC_PRE = set("「『（(【〔［[〈《<＜“‘\"'①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳⑴⑵⑶⑷⑸⑹⑺⑻⑼⑽ⒶⒷⒸⒹⒺ")  # 1文字目では、次の字まで出す
FC_SEP = {"br", "td", "th", "tr", "table", "p", "div", "li", "ul", "ol"}  # 答えの中で、改行と同じに扱うタグ


def fc_char(ch):
    """照らし合わせ用に1字ずつそろえる（空白は捨てる。全角・半角、読点の「，」「,」は同じに。字数は変えない）"""
    if ch == "\n":
        return ch
    if ch.isspace():
        return ""
    n = unicodedata.normalize("NFKC", ch)
    n = n if len(n) == 1 else ch
    return "、" if n in ",，" else n


def fc_answer(a):
    """答えの HTML → (そろえた文字列, その字の元の位置, 元の文字列, 太字の範囲のリスト)"""
    raw, bold, depth = [], [], 0
    for m in re.finditer(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)\b[^>]*>|[^<]+|<", a):
        if m.group(2):
            t = m.group(2).lower()
            if t == "b":
                depth = max(0, depth + (-1 if m.group(1) else 1))
            elif t in FC_SEP:
                raw.append("\n"); bold.append(False)
            continue
        for ch in html.unescape(m.group()):
            raw.append(ch); bold.append(depth > 0)
    norm, pos, bl = [], [], []
    for i, ch in enumerate(raw):
        n = fc_char(ch)
        if n:
            norm.append(n); pos.append(i); bl.append(bold[i])
    spans, s = [], None
    for i, b in enumerate(bl + [False]):
        if b and s is None:
            s = i
        elif not b and s is not None:
            spans.append((s, i)); s = None
    return "".join(norm), pos, "".join(raw), spans


def fc_segments(h):
    """ヒント → すき間なく当てはめる区切りのリスト。区切りは文字（str）と空欄（None）が交互に並ぶ。
    区切りと区切りの間（改行・「。」の後・…）では、答えを飛ばしてよい"""
    h = re.sub(r"<br\s*/?>", "\n", h, flags=re.I)
    segs, cur = [], []
    for part in re.split(r"(＿+|…+|\n)", h):
        if not part:
            continue
        if part[0] == "＿":
            cur.append(None)
        elif part[0] in "…\n":
            segs.append(cur); cur = []
        else:
            for k, piece in enumerate(re.split(r"(?<=。)", html.unescape(part))):
                lit = "".join(fc_char(c) for c in piece)
                if k and cur:
                    segs.append(cur); cur = []
                if lit:
                    if cur and isinstance(cur[-1], str):
                        cur[-1] += lit
                    else:
                        cur.append(lit)
    segs.append(cur)
    return [s for s in segs if s]


def fc_align(T, spans, segs, relax):
    """区切りを答え T に前から順に当てはめる → (合わない字の数, 太字に重なった点数, 空欄の範囲のタプル)。だめなら None。
    relax＝ゆるい当てはめ（空欄の前後の文が答えと違ってもよい。合わない字を数える）"""
    starts = {s: e for s, e in spans}
    ends = {e: s for s, e in spans}

    def occ(lit, i, line=False):
        """lit の出る位置（i から後。line＝その行の中だけ）"""
        stop = T.find("\n", i) if line else -1
        j = T.find(lit, i)
        while j != -1 and (stop == -1 or j + len(lit) <= stop):
            yield j
            j = T.find(lit, j + 1)

    def lcp(lit, x):
        n = 0
        while n < len(lit) and x + n < len(T) and T[x + n] == lit[n]:
            n += 1
        return n

    def score(s, e):
        return 2 if starts.get(s) == e else (1 if s in starts or e in ends else 0)

    def open_ends(q):
        """後ろに文字のない空欄（区切りの最後）が q から始まるときの、空欄の終わりの候補 → (終わり, 点数)。
        太字の頭なら太字の終わり、太字の途中なら太字の終わり、太字でなければ読点・句点・行の前まで。
        それだと後ろの区切りが当てはまらないときのために、1字だけの候補も出す（点数を下げる）"""
        e = starts.get(q)
        if e:
            yield e, 2
        else:
            e = next((e for s, e in spans if s < q < e), None)
            if e:
                yield e, 1
            else:
                e = q + 1
                while e < len(T) and T[e] not in "、。\n":
                    e += 1
                yield e, 0
        if e != q + 1:
            yield q + 1, -1

    def after(seg, k, q):
        """seg[k]（空欄）が q から始まるときの、区切りの残り → (終わり, 合わない字, 点数, 空欄)"""
        if k == len(seg) - 1:                                # 区切りの最後の空欄
            if q < len(T) and T[q] != "\n":
                for e, sc in open_ends(q):
                    yield e, 0, sc, ((q, e),)
            return
        lit, last = seg[k + 1], k + 2 == len(seg)
        found = False
        for x in occ(lit, q + 1, True):                     # 空欄の後ろの文が、そのまま答えに出る
            found = True
            for end, c2, s2, bl in (((x + len(lit), 0, 0, ()),) if last else after(seg, k + 2, x + len(lit))):
                yield end, c2, score(q, x) + s2, ((q, x),) + bl
        if not relax or found:
            return
        if last:                                             # 区切りの終わりの文が違う：頭の字が合えばよい
            best = None
            for x in occ(lit[0], q + 1, True):
                n = lcp(lit, x)
                if best is None or n > best[1]:
                    best = (x, n)
            if best:
                x, n = best
                yield x + n, 1 + len(lit) - n, score(q, x), ((q, x),)
            else:
                e = next(open_ends(q))[0]
                yield e, 1 + len(lit), 0, ((q, e),)
            return
        for x in occ(lit[0], q + 1, True):                  # 空欄と空欄の間の文が違う：頭と尻の字が合えばよい
            a = lcp(lit, x)
            for b in range(len(lit) - a, 0, -1):
                ys = list(occ(lit[-b:], x + a, True))
                if ys:
                    for y in ys:
                        for end, c2, s2, bl in after(seg, k + 2, y + b):
                            yield end, 1 + len(lit) - a - b + c2, score(q, x) + s2, ((q, x),) + bl
                    break

    def lead(seg, p):
        """区切りが空欄で始まる（前に文字がない）：後ろの文の前で終わる太字を、その空欄にする"""
        if len(seg) == 1:
            for s, e in spans:
                if s >= p:
                    yield e, 0, 2, ((s, e),)
            return
        lit, last = seg[1], len(seg) == 2
        cands = [(x, len(lit), 0) for x in occ(lit, p + 1)]
        if relax and not cands and last:
            cands = [(x, lcp(lit, x), 1) for x in occ(lit[0], p + 1)]
        for x, n, c in cands:
            if x in ends and ends[x] >= p:
                s, sc = ends[x], 2
            else:
                inb = [s for s, e in spans if s < x <= e and s >= p]
                if inb:
                    s, sc = inb[0], 1
                else:                                        # 太字でない：文・読点・行の区切りの後から
                    s, sc = x - 1, 0
                    while s > p and T[s - 1] not in "。\n、":
                        s -= 1
            if s >= x or "\n" in T[s:x]:
                continue
            c = c + (len(lit) - n if c else 0)
            for end, c2, s2, bl in (((x + n, 0, 0, ()),) if last else after(seg, 2, x + n)):
                yield end, c + c2, sc + s2, ((s, x),) + bl

    def place(seg, p):
        """区切りを、答えの p から後のどこかに当てはめる"""
        if seg[0] is None:
            yield from lead(seg, p)
            return
        lit = seg[0]
        xs = [(x, 0, 0) for x in occ(lit, p)]
        if relax and not xs:                                 # 区切りの頭の文が違う：空欄の前の尻が合えばよい
            for i in range(1, len(lit)):
                xs = [(x, i, 1 + i) for x in occ(lit[i:], p)]
                if xs:
                    break
        for x, i, c in xs:
            q = x + len(lit) - i
            if len(seg) == 1:
                yield q, c, 0, ()
            else:
                for end, c2, s2, bl in after(seg, 1, q):
                    yield end, c + c2, s2, bl

    @functools.lru_cache(maxsize=None)
    def best(si, p):
        if si == len(segs):
            return 0, 0, ()
        res = None
        for end, c, sc, bl in place(segs[si], p):
            rest = best(si + 1, end)
            if rest is not None:
                cand = (c + rest[0], sc + rest[1], bl + rest[2])
                if res is None or (cand[0], -cand[1]) < (res[0], -res[1]):   # 合わない字が少なく、太字に重なるもの
                    res = cand
        return res

    return best(0, 0)


def hint_blanks(h, a):
    """ヒント h の空欄ごとの答え（答え a の、その空欄に当たる文字列）。当てはめられないときは None"""
    T, pos, raw, spans = fc_answer(a)
    segs = fc_segments(h)
    r = fc_align(T, spans, segs, False) or fc_align(T, spans, segs, True)
    if r is None or len(r[2]) != len(re.findall(r"＿+", h)):
        return None
    out = [re.sub(r"\s+", " ", raw[pos[s]:pos[e - 1] + 1]).strip() for s, e in r[2]]
    return out if all(out) else None


def blank_split(a):
    """空欄の答えを (1文字目, 残り) に分ける（かっこ・①などで始まるときは、次の字まで1文字目に入れる）"""
    i = 0
    while i < len(a) - 1 and (a[i] in FC_PRE or a[i].isspace()):
        i += 1
    return a[:i + 1], a[i + 1:]


def render(sub, name, data, start=0):
    """start: この回より前の回のページ数の合計（ページ番号を全体の通し番号にする）"""
    # ヒント（穴埋め）のある回は、問題と答えの間にヒントの列を入れる（右を隠して解き、出てこないときはヒントだけ見る）
    has_hint = any(r[5] for r in data if r[0] not in ("h1", "h2"))
    ncol = 6 if has_hint else 5
    # 見出しの連続とその直後の問題1問を1つの tbody（keep）にまとめる
    bodies, pending = [], []
    for r in data:
        if r[0] in ("h1", "h2"):
            num, sp, rest = r[1].partition("　")  # 「第1章　…」の「第1章」は濃い金
            t = f'<span class="tn">{html.escape(num)}</span>{sp}{html.escape(rest)}' if sp and r[0] == "h1" else html.escape(r[1])
            pending.append(f'<tr class="{r[0]}"><td colspan="{ncol}">{t}</td></tr>')
        else:
            n, pg, q, a, adv, hint = r
            mark = ADV_MARK if adv else ""
            hcell = f'<td class="hint">{hint_html(hint)}</td>' if has_hint else ""
            tr = (f'<tr><td class="chk"><span class="box"></span><span class="box"></span><span class="box"></span></td><td class="no">{n}{mark}</td><td class="pg">{pg}</td>'
                  f'<td class="q">{qhtml(q)}</td>{hcell}<td class="ans">{a}</td>'
                  '</tr>')
            if pending:
                bodies.append('<tbody class="keep">' + "".join(pending) + tr + '</tbody>')
                pending = []
            else:
                bodies.append('<tbody>' + tr + '</tbody>')
    if pending:
        bodies.append('<tbody>' + "".join(pending) + '</tbody>')
    nq = sum(1 for r in data if r[0] not in ("h1", "h2"))
    if has_hint:
        note = f"ヒント・答えは右の列。隠して解き、出てこないときはヒント（穴埋め）を見る。間違えたら□に印。3回連続正解で卒業。{ADV_MARK}＝上級の範囲。"
        cols = '<col style="width:19mm"><col style="width:11mm"><col style="width:11mm"><col style="width:19%"><col style="width:27%"><col>'
        heads = "<th>チェック</th><th>No</th><th>頁</th><th>問題</th><th>ヒント</th><th>答え</th>"
    else:
        note = f"答えは右列。隠して解き、間違えたら□に印。3回連続正解で卒業。{ADV_MARK}＝上級の範囲。"
        cols = '<col style="width:19mm"><col style="width:11mm"><col style="width:11mm"><col style="width:38%"><col>'
        heads = "<th>チェック</th><th>No</th><th>頁</th><th>問題</th><th>答え</th>"
    # ページの紙の色・2ページ目からの右上の見出し・下のページ番号（通し番号）
    page_css = (f'@page {{ size: A4; margin: 15mm 12mm 14mm 12mm; background: #f7f2e8;\n'
                f'  @top-right {{ content: {css_str(sub["name"] + " " + set_name(sub) + "　" + name)}; font-family: var(--serif);'
                ' font-size: 7.5pt; letter-spacing: .12em; color: #7d5f30; }\n'
                '  @bottom-center { content: "— " counter(page) " —"; font-family: "Cormorant Garamond", serif;'
                ' font-size: 10pt; letter-spacing: .2em; color: #7d5f30; } }\n'
                '@page :first { @top-right { content: none; } }\n'
                f'html {{ counter-reset: page {start}; }}')
    return f"""<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8">{PDF_FONTS}<style>{CSS}
{page_css}</style></head><body>
<header class="cv"><div><div class="eb">{html.escape(sub["en"])} · {html.escape(sub.get("set_en", "Web Review"))}</div>
<div class="ttl">{html.escape(sub["name"])} {set_html(sub)}</div><div class="lead">公認会計士試験</div></div>
<div class="cvr"><span class="ln">{lesson_no(name)}</span><span><span class="lname">{html.escape(name)}</span><span class="n">{nq}問</span></span></div></header>
<div class="sub">{note}</div>
<table><colgroup>{cols}</colgroup>
<thead><tr>{heads}</tr></thead>
{''.join(bodies)}</table></body></html>"""


# ---------- 見た目の共通部分（入口ページと web確認問題） ----------
# 紺の表紙・生成りの紙・金のアクセント。本文は大きめ・行間広め・コントラスト 4.5:1 以上（勉強で読みやすいように）
FONTS = """<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho:wght@500;700&family=Klee+One:wght@400;600&family=Zen+Old+Mincho:wght@400;700&family=Cormorant+Garamond:ital,wght@0,500;0,600;1,500&display=swap">"""

BASE_CSS = """  :root {
    --paper: #f5f1e8; --card: #fffdf9; --tint: #fbf6ef;
    --ink: #1d2943; --ink2: #4f576b; --mute: #6b7080;
    --line: #e9e2d4; --line2: #d9cebb;
    --navy: #1b2644; --cream: #f6efdf; --gold: #a37d45; --gold-d: #7d5f30; --gold-l: #dcc08a;
    --red: #b3332a; --red-d: #8e1f17; --green: #2c7a52; --amber: #8a5d00; --blue: #2a5d9c;
    --sans: -apple-system, BlinkMacSystemFont, "Hiragino Sans", "Noto Sans CJK JP", sans-serif;
    --serif-en: "Cormorant Garamond", "Times New Roman", serif;
    --shadow: 0 1px 2px rgba(27, 38, 68, .05), 0 8px 24px rgba(27, 38, 68, .06);
  }
  html { -webkit-text-size-adjust: 100%; font-variant-numeric: lining-nums; }   /* 英字の明朝の数字も、読みやすい揃った形に */
  body { margin: 0; background: var(--paper); color: var(--ink); font-family: var(--sans); -webkit-tap-highlight-color: transparent; }
  .wrap { max-width: 720px; margin: 0 auto; padding: 0 16px; box-sizing: border-box; }
  /* 表紙（紺の帯。右上に § の透かし、下端に金の細線） */
  .cover { position: relative; overflow: hidden; color: var(--cream);
    background: radial-gradient(120% 140% at 100% 0%, rgba(62, 86, 145, .55) 0%, rgba(62, 86, 145, 0) 60%),
      linear-gradient(165deg, #22305a 0%, #1a2546 55%, #131b35 100%); }
  .cover::before { content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 1px;
    background: linear-gradient(90deg, rgba(220, 192, 138, 0), rgba(220, 192, 138, .8) 50%, rgba(220, 192, 138, 0)); }
  .cover::after { content: "§"; position: absolute; right: -12px; top: -56px; font-family: var(--serif-en); font-size: 250px;
    line-height: 1; color: rgba(220, 192, 138, .08); pointer-events: none; }
  .cover .wrap { position: relative; z-index: 1; }
  .eb { font-family: var(--serif-en); font-style: italic; font-weight: 500; letter-spacing: .14em; color: var(--gold-l); }
  /* タイトルの文字（web確認問題の設定画面で選ぶ。入口ページと共通）：s＝標準、a＝上品な明朝、c＝手書き風、d＝クラシック明朝 */
  [data-tf=a] .disp { font-family: "Shippori Mincho", "Hiragino Mincho ProN", serif; }
  [data-tf=c] .disp { font-family: "Klee One", serif; font-weight: 600; }
  [data-tf=d] .disp { font-family: "Zen Old Mincho", "Hiragino Mincho ProN", serif; }"""


# ---------- 問題集のページと間違いノートで共通の部品 ----------
# 「‹ 戻る」のボタン（紺の表紙の中）
BACK_CSS = """  .back { display: inline-flex; align-items: center; color: var(--cream); text-decoration: none; font-size: 14px;
    padding: 8px 14px; border-radius: 999px; border: 1px solid rgba(246, 239, 223, .3); background: rgba(255, 255, 255, .05); }"""

# 絞り込みのドロップダウン
SEL_CSS = """  .sel { position: relative; display: inline-block; }
  .sel select { -webkit-appearance: none; appearance: none; font: inherit; font-size: 15px; font-weight: 700;
    color: var(--ink); background: var(--card); border: 1px solid var(--line2); border-radius: 999px;
    padding: 8px 34px 8px 16px; cursor: pointer; box-shadow: 0 1px 2px rgba(27, 38, 68, .05); }
  .sel::after { content: "▾"; position: absolute; right: 14px; top: 50%; transform: translateY(-50%);
    color: var(--gold); pointer-events: none; font-size: 13px; }
  .sel.on select { background: var(--navy); color: var(--cream); border-color: var(--navy); }
  .sel.on::after { color: var(--gold-l); }"""

# 日付の計算（日付は "YYYY-MM-DD"）
DATE_JS = """  function dayOf(d) {
    return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2);
  }
  function today() { return dayOf(new Date()); }
  function addDays(s, n) { var p = s.split("-"); return dayOf(new Date(+p[0], +p[1] - 1, +p[2] + n)); }
  function daysBetween(a, b) {    // a の日から b の日まで何日か
    var p = a.split("-"), q = b.split("-");
    return Math.round((new Date(+q[0], +q[1] - 1, +q[2]) - new Date(+p[0], +p[1] - 1, +p[2])) / 864e5);
  }"""

# ヌルッと開く・閉じる動き（reduceMotion＝「視差効果を減らす」がオンか、を先に決めておく）
SLIDE_JS = """  // box をヌルッと開く・閉じる（高さ・上下の余白・透明度）。dur＝かける時間（なければ中身の高さから決める。0＝すぐ）。
  // 動いている途中なら、そこから逆へ。かけた時間を返す（いっしょに動かすものを同じ時間で動かすため）
  function slide(box, opening, dur) {
    if (box._anim) { box._anim.cancel(); box._anim = null; box.style.overflow = ""; }
    if (reduceMotion || !box.animate || dur === 0) { box.hidden = !opening; return 0; }
    box.hidden = false;
    var cs = getComputedStyle(box), h = box.offsetHeight;
    var shut = { height: "0px", marginTop: "0px", marginBottom: "0px", paddingTop: "0px", paddingBottom: "0px", opacity: 0 };
    var full = { height: h + "px", marginTop: cs.marginTop, marginBottom: cs.marginBottom, paddingTop: cs.paddingTop,
      paddingBottom: cs.paddingBottom, opacity: 1 };
    if (!dur) { var ms = Math.min(620, 380 + h / 5); dur = opening ? ms : ms * 0.7; }
    box.style.overflow = "hidden";
    var an = box._anim = box.animate(opening ? [shut, full] : [full, shut], { duration: dur, easing: "cubic-bezier(.25, .8, .25, 1)" });
    an.onfinish = function () {
      if (box._anim !== an) return;
      box._anim = null; box.style.overflow = "";
      if (!opening) box.hidden = true;
    };
    return dur;
  }"""


INDEX = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Cache-Control" content="no-cache">
<meta name="theme-color" content="#1b2644">
<title>web確認問題</title>
__FONTS__
<script>
  // タイトルの文字（web確認問題の設定画面で選ぶ。この端末に保存）と、選んでいる科目を、描画の前に反映する
  // 科目：#sub=科目のid が付いていればそれ、なければこの端末で前に選んだ科目（最初は DEFAULT_SUB＝企業法）
  (function () {
    var de = document.documentElement, ids = __SUBIDS__, def = __SUBDEF__, h = location.hash.match(/^#sub=(\\w+)$/), sub = null;
    try { de.dataset.tf = localStorage.getItem("kigyoho-font-title") || "a"; sub = localStorage.getItem("kigyoho-subject"); }
    catch (e) { de.dataset.tf = "a"; }
    if (h) sub = h[1];
    de.dataset.sub = ids.indexOf(sub) >= 0 ? sub : def;
  })();
</script>
<style>
__BASE__
  .wrap { max-width: 600px; }
  .cover { padding: 22px 0 70px; }
  .cover .top { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; }
  .cover .eb { font-size: 16px; }
  .date { font-family: var(--serif-en); font-size: 15px; font-weight: 500; letter-spacing: .1em; color: rgba(246, 239, 223, .75); }
  h1 { margin: 14px 0 8px; font-size: 36px; font-weight: 700; letter-spacing: .08em; line-height: 1.25; color: #f8f2e4; }
  h1 small { display: inline-block; margin-left: .35em; font-size: .62em; letter-spacing: .14em; color: var(--gold-l); }
  .lead { margin: 0; font-size: 13px; letter-spacing: .24em; color: rgba(246, 239, 223, .78); }
  /* 間違いノート（計算問題のミス。どの科目を選んでいても出す）：表紙の右側のボタン。数字は件数 */
  .ldr { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .mnl { display: inline-flex; align-items: baseline; gap: 7px; padding: 6px 14px 7px; border-radius: 999px; font-size: 14px; font-weight: 700;
    letter-spacing: .06em; text-decoration: none; color: var(--cream); background: rgba(255, 255, 255, .06); border: 1px solid rgba(220, 192, 138, .5); }
  .mnl b { font-family: var(--serif-en); font-size: 18px; font-weight: 600; line-height: 1; letter-spacing: 0; color: var(--gold-l); }
  .mnl::after { content: "›"; color: var(--gold-l); }
  .mnl:active { background: rgba(255, 255, 255, .14); }
  /* 科目の切り替え（表紙の中。選んでいる科目は金色）。金の下地（.ind）がヌルッと滑って選んだ科目に移る */
  .subj { position: relative; display: inline-flex; gap: 4px; margin-top: 18px; padding: 4px; border-radius: 999px;
    background: rgba(255, 255, 255, .06); border: 1px solid rgba(220, 192, 138, .32); }
  .subj button { position: relative; z-index: 1; font: inherit; font-size: 15px; font-weight: 700; letter-spacing: .1em;
    color: rgba(246, 239, 223, .82); background: none; border: 0; border-radius: 999px; padding: 8px 20px; min-height: 38px;
    cursor: pointer; transition: color .35s; }
  .subj .ind { position: absolute; top: 4px; bottom: 4px; left: 0; width: 0; border-radius: 999px; pointer-events: none;
    background: linear-gradient(135deg, #efd8a2 0%, #d0a865 100%); box-shadow: 0 4px 12px rgba(0, 0, 0, .18);
    transition: transform .45s cubic-bezier(.25, .8, .25, 1), width .45s cubic-bezier(.25, .8, .25, 1); }
  /* 科目が4つなので、狭い画面（iPhone）ではタブを表紙の幅いっぱいに並べ、左右の余白を詰める（文字も画面の幅に合わせて少し小さく） */
  @media (max-width: 560px) {
    .subj { display: flex; }
    .subj button { flex: 1 1 auto; padding: 8px 4px; font-size: min(15px, 3.9vw); letter-spacing: .06em; }
  }
  /* 切り替えた科目のタイトル・カードは、切り替えた向き（右の科目なら右）からふわっと出る */
  h1 .only { display: inline-block; }
  .sw-in { animation: swIn .5s cubic-bezier(.25, .8, .25, 1) both; }
  @keyframes swIn { from { opacity: 0; transform: translateX(var(--sw-dx, 0)); } to { opacity: 1; transform: none; } }
  @media (prefers-reduced-motion: reduce) { .subj button, .subj .ind { transition: none; } .sw-in { animation: none; } }
__SUBCSS__
  main.wrap { position: relative; margin-top: -44px; padding-bottom: 48px; }
  /* web確認問題（表紙に少し重ねる） */
  .feat { position: relative; display: grid; grid-template-columns: 1fr auto; align-items: center; gap: 2px 16px;
    padding: 18px 18px 18px 24px; border-radius: 18px; text-decoration: none; color: var(--ink);
    background: var(--card); border: 1px solid rgba(176, 138, 79, .35); overflow: hidden;
    box-shadow: 0 2px 4px rgba(27, 38, 68, .06), 0 16px 36px rgba(27, 38, 68, .14); }
  .feat::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4px;
    background: linear-gradient(180deg, #e7cd94, #b38a4b); }
  .feat .fe { grid-column: 1; font-family: var(--serif-en); font-style: italic; font-size: 15px; letter-spacing: .14em; color: var(--gold-d); }
  .feat .ft { grid-column: 1; font-size: 23px; font-weight: 700; letter-spacing: .06em; line-height: 1.4; }
  .feat .ft em { font-family: var(--serif-en); font-style: italic; font-weight: 500; font-size: 1.15em; letter-spacing: 0;
    margin-right: .06em; color: var(--gold-d); }
  .feat .ft .nw { white-space: nowrap; }  /* 科目名が長いときは「web確認問題」の前で折り返す */
  .feat .fd { grid-column: 1; font-size: 13px; color: var(--ink2); margin-top: 2px; }
  .feat .fn { grid-column: 2; grid-row: 1 / span 3; display: flex; flex-direction: column; align-items: center; justify-content: center;
    width: 66px; height: 66px; border-radius: 50%; background: var(--navy); color: var(--cream); font-size: 11px;
    box-shadow: inset 0 0 0 1px rgba(220, 192, 138, .55), inset 0 0 0 4px var(--navy), inset 0 0 0 5px rgba(220, 192, 138, .3); }
  .feat .fn b { font-family: var(--serif-en); font-size: 26px; font-weight: 600; line-height: 1; }
  .feat:active { transform: scale(.99); }
  /* 授業の回 */
  .lh { display: flex; align-items: baseline; gap: 10px; margin: 30px 2px 12px; font-size: 16px; font-weight: 700;
    color: var(--ink); letter-spacing: .06em; }
  .lh .eb { font-size: 16px; color: var(--gold-d); letter-spacing: .12em; }
  .lh small { margin-left: auto; font-size: 12px; font-weight: 400; color: var(--mute); letter-spacing: .02em; }
  ul.les { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
  @media (min-width: 560px) { ul.les { grid-template-columns: 1fr 1fr; } }
  /* 回のカード：左（数字・回の名前）を押すとその回の web確認問題、右端の PDF を押すとその回の PDF */
  .les li { display: flex; align-items: stretch; border-radius: 14px; overflow: hidden;
    background: var(--card); border: 1px solid var(--line); box-shadow: var(--shadow); }
  .les a { text-decoration: none; color: var(--ink); }
  .les a:active { background: var(--tint); }
  .lm { flex: 1; min-width: 0; display: flex; align-items: center; gap: 14px; padding: 14px 0 14px 16px; }
  .lpw { flex: none; display: flex; align-items: center; padding: 0 16px 0 12px; }   /* PDF はカードの高さいっぱいが押せる範囲 */
  .ln { flex: none; width: 46px; padding-right: 12px; border-right: 1px solid var(--line); text-align: center;
    font-family: var(--serif-en); font-size: 32px; font-weight: 600; line-height: 1; color: var(--gold); }
  .lt { flex: 1; display: flex; flex-direction: column; gap: 2px; }
  .lname { font-size: 19px; font-weight: 700; letter-spacing: .06em; }
  .lname .lw { white-space: nowrap; }   /* 「入門 第1回」は空白のところで折り返す */
  .les .n { font-size: 12.5px; color: var(--mute); }
  .empty { margin: 0; padding: 22px 16px; border-radius: 14px; border: 1px dashed var(--line2); text-align: center;
    font-size: 14px; color: var(--ink2); background: var(--card); }
  .lp { flex: none; font-size: 11px; font-weight: 700; letter-spacing: .08em; color: var(--gold-d);
    border: 1px solid rgba(163, 125, 69, .5); border-radius: 999px; padding: 3px 9px; }
  /* 問題集が2つ以上の科目：問題集ごとのカード（上＝その問題集を開く、下の帯＝今日の復習） */
  .setc { position: relative; margin-bottom: 12px; border-radius: 18px; background: var(--card); border: 1px solid rgba(176, 138, 79, .35);
    overflow: hidden; box-shadow: 0 2px 4px rgba(27, 38, 68, .06), 0 10px 26px rgba(27, 38, 68, .1); }
  .setc:first-child { box-shadow: 0 2px 4px rgba(27, 38, 68, .06), 0 16px 36px rgba(27, 38, 68, .14); }
  .setc::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4px; z-index: 1;
    background: linear-gradient(180deg, #e7cd94, #b38a4b); }
  .sm { display: grid; grid-template-columns: 1fr auto; align-items: center; gap: 2px 16px; padding: 16px 18px 14px 24px;
    text-decoration: none; color: var(--ink); }
  .sm .fe, .sm .ft, .sm .fd { grid-column: 1; }
  .sm .fe { font-family: var(--serif-en); font-style: italic; font-size: 14px; letter-spacing: .14em; color: var(--gold-d); }
  .sm .ft { font-size: 21px; font-weight: 700; letter-spacing: .06em; line-height: 1.35; }
  .sm .fd { font-size: 12.5px; color: var(--ink2); margin-top: 2px; }
  .sm .fn { grid-column: 2; grid-row: 1 / span 3; display: flex; flex-direction: column; align-items: center; justify-content: center;
    width: 58px; height: 58px; border-radius: 50%; background: var(--navy); color: var(--cream); font-size: 10.5px;
    box-shadow: inset 0 0 0 1px rgba(220, 192, 138, .55), inset 0 0 0 4px var(--navy), inset 0 0 0 5px rgba(220, 192, 138, .3); }
  .sm .fn b { font-family: var(--serif-en); font-size: 23px; font-weight: 600; line-height: 1; }
  .st { display: flex; align-items: baseline; gap: 10px; padding: 9px 18px 10px 24px; border-top: 1px solid var(--line);
    text-decoration: none; color: var(--ink); background: var(--tint); font-size: 13px; }
  .st .stl { font-weight: 700; color: var(--ink2); letter-spacing: .06em; }
  .st .stn { font-weight: 700; white-space: nowrap; }
  .st .stn b { font-family: var(--serif-en); font-size: 22px; font-weight: 600; line-height: 1; margin-right: 2px; }
  .st.go .stn::after { content: " ›"; color: var(--gold-d); }
  .st .stw { margin-left: auto; font-size: 11.5px; color: var(--mute); }
  .sm:active, .st:active { background: #f3ecdf; }
  .multi .rv { margin-top: 0; }
  /* 回ごとの行（問題集が2つ以上）：その回の問題がある問題集のピル（押すとその問題集のその回） */
  .les li.mx { align-items: center; gap: 12px; padding: 12px 14px 12px 16px; }
  .mx .ln { padding-right: 12px; }
  .mx .lt { min-width: 0; }
  .lps { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 6px; margin-left: auto; }
  .les .lpl { display: inline-flex; align-items: baseline; gap: 5px; padding: 5px 11px; border-radius: 999px; font-size: 12.5px;
    font-weight: 700; letter-spacing: .04em; color: var(--gold-d); border: 1px solid rgba(163, 125, 69, .5); background: #fff; }
  .lpl b { font-family: var(--serif-en); font-size: 15px; font-weight: 600; color: var(--ink); }
  @media (min-width: 560px) { ul.mxl { grid-template-columns: 1fr; } }   /* ピルが並ぶので1列のまま */
  /* 前に使っていた問題集（その科目の部分のいちばん下に小さく。ページ・記録はそのまま残っている） */
  .arc { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 30px; padding: 11px 16px;
    border-radius: 12px; border: 1px dashed var(--line2); color: var(--ink2); text-decoration: none; font-size: 13.5px; }
  .arc .ae { display: block; font-family: var(--serif-en); font-style: italic; font-size: 13px; letter-spacing: .12em; color: var(--gold-d); }
  .arc .an { flex: none; font-size: 12.5px; color: var(--mute); }
  .arc:active { background: var(--tint); }
  /* 科目のタブの、今日の復習の数 */
  .subj .bd { position: absolute; top: -7px; right: -3px; min-width: 18px; height: 18px; box-sizing: border-box; padding: 0 5px;
    border-radius: 9px; background: var(--red); color: #fff; font: 700 11px/18px var(--sans); letter-spacing: 0; text-align: center;
    box-shadow: 0 0 0 2px var(--navy); }
  .subj .bd[hidden] { display: none; }
  /* 今日の復習と、これから7日間の見込み（今日＝金、ほかの日＝控えめな色。数字は今日と一番多い日だけ。各日の数は棒を押すと出る） */
  .rv { display: flex; align-items: stretch; gap: 16px; margin-top: 12px; padding: 14px 16px 12px; border-radius: 16px;
    background: var(--card); border: 1px solid var(--line); box-shadow: var(--shadow); }
  .rvt { flex: none; display: flex; flex-direction: column; justify-content: center; gap: 2px; min-width: 96px;
    text-decoration: none; color: var(--ink); padding-right: 16px; border-right: 1px solid var(--line); }
  .rvt .rl { font-size: 13px; font-weight: 700; letter-spacing: .06em; color: var(--ink2); }
  .rvt .rn { font-size: 14px; font-weight: 700; white-space: nowrap; }
  .rvt .rn b { font-family: var(--serif-en); font-size: 36px; font-weight: 600; line-height: 1; margin-right: 2px; }
  .rvt.go .rn::after { content: " ›"; color: var(--gold-d); }
  .rvt .rw { font-size: 11.5px; color: var(--mute); line-height: 1.4; }
  .rvt .rw:empty { display: none; }
  .fcw { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .fch { font-size: 11.5px; color: var(--mute); letter-spacing: .04em; margin-bottom: 2px; }
  .fc { position: relative; flex: 1; display: flex; }
  .fcc { flex: 1; min-width: 24px; display: flex; flex-direction: column; align-items: center; cursor: default; outline: none; }
  .fcv { height: 15px; font-family: var(--serif-en); font-size: 15px; font-weight: 600; line-height: 15px; color: var(--ink); }
  .fcb { width: 100%; height: 36px; display: flex; align-items: flex-end; justify-content: center; border-bottom: 1px solid var(--line2); }
  .fcb i { display: block; width: 12px; border-radius: 4px 4px 0 0; background: #8a93a8; transition: filter .15s; }
  .fcc.now .fcb i { background: #b07a1e; }
  .fcc:hover .fcb i, .fcc:focus-visible .fcb i, .fcc.on .fcb i { filter: brightness(1.12); }
  .fcc:focus-visible .fcl { text-decoration: underline; }
  .fcl { margin-top: 3px; font-size: 11px; color: var(--ink2); }
  .fcc.now .fcl { font-weight: 700; color: var(--ink); }
  .fct { position: absolute; bottom: calc(100% + 2px); transform: translateX(-50%); z-index: 2; pointer-events: none;
    white-space: nowrap; font-size: 12px; color: var(--cream); background: var(--navy); border-radius: 7px; padding: 4px 8px;
    box-shadow: 0 4px 12px rgba(27, 38, 68, .18); }
  .fct b { font-family: var(--serif-en); font-size: 15px; font-weight: 600; margin-right: 4px; }
  .fct[hidden] { display: none; }
</style>
</head>
<body>
<header class="cover">
  <div class="wrap">
    <div class="top">__SUBEN__<span class="date" id="date"></span></div>
    <h1 class="disp">__SUBNAME__<small>__SUBSET__</small></h1>
    <div class="ldr"><p class="lead">公認会計士試験</p><a class="mnl" data-fresh href="__MISSPAGE__"><span class="disp">__MISSNAME__</span>__MISSN__</a></div>
    <nav class="subj" aria-label="科目">__TABS__</nav>
  </div>
</header>
<main class="wrap">
__SECTIONS__</main>
<script>
  // 今日の日付（表紙の右上）
  (function () {
    var d = new Date(), W = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
    document.getElementById("date").textContent = d.getFullYear() + "." + (d.getMonth() + 1) + "." + d.getDate() + " " + W[d.getDay()];
  })();
  // 毎回ちがう ?v= を付けて、キャッシュではなく最新の PDF・web確認問題を取りに行く。
  // web確認問題へは #les=回の名前 を付ける（回のカード＝その回だけ、web確認問題のカード＝#les= で全回）
  document.querySelectorAll("a[data-pdf], a[data-fresh]").forEach(function (a) {
    a.addEventListener("click", function (e) {
      e.preventDefault();
      var les = a.getAttribute("data-les"), f = a.getAttribute("data-f");
      location.href = a.getAttribute("href") + "?v=" + Date.now() +
        (les === null ? "" : "#les=" + encodeURIComponent(les) + (f ? "&f=" + f : ""));
    });
  });
  // 科目の切り替え（この端末に保存）。#sub= は読んだら URL から消す
  // 金の下地（.ind）がヌルッと滑って選んだ科目に移り、その科目のタイトル・カードは切り替えた向きからふわっと出る
  //（「視差効果を減らす」がオンの端末ではすぐ切り替わる）
  (function () {
    var de = document.documentElement, nav = document.querySelector(".subj"), ids = __SUBIDS__;
    var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
    var ind = document.createElement("span");
    ind.className = "ind";
    nav.insertBefore(ind, nav.firstChild);
    function place(anim) {
      var b = nav.querySelector('button[data-sub="' + de.dataset.sub + '"]');
      if (!b) return;
      var r = b.getBoundingClientRect(), n = nav.getBoundingClientRect();
      if (!anim) ind.style.transition = "none";
      ind.style.width = r.width + "px";
      ind.style.transform = "translateX(" + (r.left - n.left - nav.clientLeft) + "px)";
      if (!anim) { void ind.offsetWidth; ind.style.transition = ""; }
    }
    place(false);
    nav.classList.add("ready");
    // 文字（Google Fonts）が読み込まれるとタブの幅が変わるので、そのときと画面の幅が変わったときは置き直す
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { place(false); });
    window.addEventListener("load", function () { place(false); });
    window.addEventListener("resize", function () { place(false); });
    nav.querySelectorAll("button").forEach(function (b) {
      b.addEventListener("click", function () {
        var from = ids.indexOf(de.dataset.sub), to = ids.indexOf(b.dataset.sub);
        if (from === to) return;
        de.dataset.sub = b.dataset.sub;
        try { localStorage.setItem("kigyoho-subject", b.dataset.sub); } catch (e) {}
        place(!reduce);
        if (reduce) return;
        var dx = (to > from ? 14 : -14) + "px";   // 14px＝画面の端の余白（16px）より小さく（横にはみ出さない）
        document.querySelectorAll('.only[data-sub="' + b.dataset.sub + '"]').forEach(function (el) {
          el.classList.remove("sw-in");
          void el.offsetWidth;            // 続けて押したときも、はじめから動かす
          el.style.setProperty("--sw-dx", dx);
          el.classList.add("sw-in");
        });
      });
    });
  })();
  if (/^#sub=/.test(location.hash)) {
    try { localStorage.setItem("kigyoho-subject", document.documentElement.dataset.sub); } catch (e) {}
    history.replaceState(null, "", location.pathname + location.search);
  }
  // 入口ページ自体が古いキャッシュでも、問題数は毎回最新の counts.json（科目ごと）から表示し直す
  function refreshCounts() {
    var byFile = {};
    document.querySelectorAll("[data-counts]").forEach(function (el) {
      var f = el.getAttribute("data-counts");
      (byFile[f] = byFile[f] || []).push(el);
    });
    Object.keys(byFile).forEach(function (f) {
      fetch(f + "?v=" + Date.now(), { cache: "no-store" })
        .then(function (r) { return r.json(); })
        .then(function (counts) {
          byFile[f].forEach(function (el) {
            // 回のピル（data-name つき）は数だけ、科目の部分は回のカードの「N問」
            var items = el.hasAttribute("data-name") ? [el] : el.querySelectorAll("li[data-name]");
            Array.prototype.forEach.call(items, function (li) {
              var name = li.getAttribute("data-name"), n = li.querySelector(".n");
              if (n && name in counts) n.textContent = counts[name] + (li.tagName === "LI" ? "問" : "");
            });
          });
        })
        .catch(function () {});
    });
  }
  refreshCounts();
  window.addEventListener("pageshow", refreshCounts);
__SRJS__
  // ---- 今日の復習と、これから7日間の見込み（科目ごと。web確認問題と同じ計算） ----
  // この端末の記録ですぐ出し、クラウドの記録を取り直したら出し直す（入口ページからは記録を書き換えない）
  function capNow() { try { return +localStorage.getItem("kigyoho-daily-cap") || 0; } catch (e) { return 0; } }
  function localMarks(sec) { try { return merge(JSON.parse(localStorage.getItem(sec.dataset.marks)) || {}, {}); } catch (e) { return {}; } }
  var cloudMarks = {};             // 同期の保存先ごとの、クラウドの記録
  // 問題集1つ分：今日の復習の数（1日の上限も問題集のページと同じ）と、これから7日間の数
  function setReview(el) {
    var marks = merge(localMarks(el), cloudMarks[el.dataset.cloud] || {});
    var byH = {}, t = today();
    Object.keys(marks).forEach(function (k) { byH[hid(k)] = k; });
    var list = (el.dataset.q ? el.dataset.q.split(" ") : []).map(function (h) {
      var k = byH[h];
      return k ? { id: k, m: marks[k] } : { id: h, m: null };
    });
    var td = pickToday(list, capNow()), n0 = Object.keys(td.pick).length, days = [n0, 0, 0, 0, 0, 0, 0];
    list.forEach(function (x) {
      if (!x.m) return;
      var L = ladder(x.m, x.id), k = L.due === null ? -1 : daysBetween(t, L.due);
      if (k >= 1 && k <= 6) days[k]++;
    });
    // 問題集のカードの「今日の復習」（問題集が2つ以上の科目。押すとその問題集を「今日の復習」で開く）
    var st = el.querySelector(":scope > .st");
    if (st) {
      st.querySelector(".stn").innerHTML = n0 ? "<b>" + n0 + "</b>問" : (td.solved ? "完了 ✓" : "なし");
      st.querySelector(".stw").textContent = td.wait ? "ほか " + td.wait + "問は明日以降" : "";
      st.classList.toggle("go", n0 > 0 || td.doneN > 0);   // 今日の分が済んでも、今日の復習の一覧を開ける
      st.setAttribute("data-f", n0 || td.doneN ? "today" : "");
    }
    return { n0: n0, days: days, wait: td.wait, solved: td.solved, doneN: td.doneN };
  }
  // 科目の部分：問題集ごとの数を足して、タブの数・今日の復習・これから7日間を出す
  function showSection(sec) {
    var els = sec.hasAttribute("data-q") ? [sec] : Array.prototype.slice.call(sec.querySelectorAll(".setc[data-q]"));
    var n0 = 0, wait = 0, solved = 0, doneN = 0, days = [0, 0, 0, 0, 0, 0, 0], t = today(), W = "日月火水木金土";
    els.forEach(function (el) {
      var r = setReview(el);
      n0 += r.n0; wait += r.wait; solved += r.solved; doneN += r.doneN;
      r.days.forEach(function (n, k) { days[k] += n; });
    });
    // タブの数
    var bd = document.querySelector('.subj button[data-sub="' + sec.dataset.sub + '"] .bd');
    bd.textContent = n0; bd.hidden = !n0;
    // 今日の復習（問題集が1つなら、押すとその問題集を「今日の復習」で開く。2つ以上なら合計だけ）
    var a = sec.querySelector(".rvt");
    a.querySelector(".rn").innerHTML = n0 ? "<b>" + n0 + "</b>問" : (solved ? "完了 ✓" : "なし");
    a.querySelector(".rw").textContent = wait ? "ほか " + wait + "問は明日以降" : "";
    if (a.tagName === "A") {
      a.classList.toggle("go", n0 > 0 || doneN > 0);
      a.setAttribute("data-f", n0 || doneN ? "today" : "");
    }
    // これから7日間：今日の値と、一番多い日の値だけ数字で出す（各日の数は棒を押す・なぞると出る）
    var fc = sec.querySelector(".fc"), max = Math.max.apply(null, days), peak = days.indexOf(max);
    fc.textContent = "";
    var tip = document.createElement("div");
    tip.className = "fct"; tip.hidden = true;
    days.forEach(function (n, k) {
      var p = addDays(t, k).split("-"), wd = W.charAt(new Date(+p[0], +p[1] - 1, +p[2]).getDay());
      var col = document.createElement("div"), v = document.createElement("span"), b = document.createElement("span");
      var bar = document.createElement("i"), lb = document.createElement("span");
      var when = k === 0 ? "今日" : (+p[1]) + "/" + (+p[2]) + "（" + wd + "）";
      col.className = "fcc" + (k === 0 ? " now" : "");
      col.setAttribute("role", "listitem"); col.tabIndex = 0;
      col.setAttribute("aria-label", when + " " + n + "問");
      v.className = "fcv"; v.textContent = n && (k === 0 || k === peak) ? n : "";
      b.className = "fcb";
      bar.style.height = (n ? Math.max(3, Math.round(n / max * 34)) : 0) + "px";
      lb.className = "fcl"; lb.textContent = k === 0 ? "今日" : wd;
      b.appendChild(bar); col.appendChild(v); col.appendChild(b); col.appendChild(lb);
      function show() {
        tip.textContent = "";
        var nb = document.createElement("b"); nb.textContent = n + "問";
        tip.appendChild(nb); tip.appendChild(document.createTextNode(when));
        tip.hidden = false;
        var half = tip.offsetWidth / 2, c = col.offsetLeft + col.offsetWidth / 2;
        tip.style.left = Math.min(Math.max(c, half), fc.clientWidth - half) + "px";   // 端の棒でも、はみ出さないように
        fc.querySelectorAll(".fcc.on").forEach(function (c) { c.classList.remove("on"); });
        col.classList.add("on");
      }
      function hide() { tip.hidden = true; col.classList.remove("on"); }
      col.addEventListener("pointerenter", function (e) { if (e.pointerType === "mouse") show(); });
      col.addEventListener("pointerleave", function (e) { if (e.pointerType === "mouse") hide(); });
      col.addEventListener("click", show);                     // 指で押したとき（ほかを押すと消える）
      col.addEventListener("focus", function () { if (col.matches(":focus-visible")) show(); });   // キーボードで選んだとき
      col.addEventListener("blur", hide);
      fc.appendChild(col);
    });
    fc.appendChild(tip);
  }
  document.addEventListener("pointerdown", function (e) {     // 棒の外を押したら、吹き出しを消す
    if (e.target.closest && e.target.closest(".fc")) return;
    document.querySelectorAll(".fct").forEach(function (t) { t.hidden = true; });
    document.querySelectorAll(".fcc.on").forEach(function (c) { c.classList.remove("on"); });
  });
  function refreshReviews() {
    var secs = document.querySelectorAll("section[data-sub]"), clouds = {};
    secs.forEach(showSection);
    document.querySelectorAll("[data-cloud]").forEach(function (el) { clouds[el.dataset.cloud] = 1; });
    Object.keys(clouds).forEach(function (c) {
      cloudGet(c).then(function (d) {
        cloudMarks[c] = (d && d.marks) || {};
        secs.forEach(showSection);
      }).catch(function () {});        // つながらないときは、この端末の記録のまま
    });
  }
  refreshReviews();
  document.addEventListener("visibilitychange", function () { if (!document.hidden) refreshReviews(); });
  window.addEventListener("pageshow", function (e) { if (e.persisted) refreshReviews(); });
</script>
</body>
</html>
"""


# ---------- 更新チェック（ホーム画面のアプリなどで古い版が残らないように） ----------
# ページを開いたとき・アプリに戻ったときに公開中のページを取り直し、版が違えば新しい URL で開き直す。
# 版はページの中身のハッシュ（中身が変わったときだけ変わる）。
UPDATE_JS = """<script>
  var APP_VERSION = "__VER__";
  async function checkUpdate() {
    try {
      var r = await fetch(location.pathname + "?t=" + Date.now(), { cache: "no-store" });
      if (!r.ok) return;
      var m = (await r.text()).match(/APP_VERSION = "([0-9a-f]+)"/);
      if (m && m[1] !== APP_VERSION && location.search.indexOf("v=" + m[1]) < 0)
        location.replace(location.pathname + "?v=" + m[1] + location.hash);
    } catch (e) {}
  }
  checkUpdate();
  document.addEventListener("visibilitychange", function () { if (!document.hidden) checkUpdate(); });
</script>
"""


def with_version(page):
    """</body> の前に更新チェックを入れ、中身のハッシュを版として埋め込む"""
    ver = hashlib.sha1(page.encode("utf-8")).hexdigest()[:12]
    return page.replace("</body>", UPDATE_JS.replace("__VER__", ver) + "</body>", 1)


# ---------- 復習の計算（web確認問題と入口ページで共通の JS） ----------
# 試験（名前・初日・最終日。"YYYY-MM-DD"、早い順）。次の試験（初日が今日以降で一番早いもの）の初日を試験日として寄せる。
# 空なら試験日の寄せはしない。3科目（企業法・監査論・管理会計論）とも短答式・論文式の両方にある
EXAMS = [
    ("短答式", "2027-05-23", "2027-05-23"),
    ("論文式", "2027-08-20", "2027-08-22"),
]
# 試験日の何日前から何日前までに寄せるか（直前の2週間はテキストを回すので空けておく）
EXAM_PULL = (28, 14)

SR_JS = """  // ---- 復習の計算（web確認問題・入口ページで共通。build.py の SR_JS） ----
  var SUPA_URL = "https://bspylkvejufqinglwfga.supabase.co";
  var SUPA_KEY = "__KEY__";
  var H = { apikey: SUPA_KEY, Authorization: "Bearer " + SUPA_KEY };
  async function cloudGet(key) {
    var res = await fetch(SUPA_URL + "/rest/v1/dayflow_data?user_email=eq." + encodeURIComponent(key) + "&select=data",
      { headers: H, cache: "no-store" });
    if (!res.ok) throw "取得 HTTP " + res.status;
    var rows = await res.json();
    return rows[0] ? rows[0].data : null;
  }
__DATEJS__
  function norm(x) {
    if (Array.isArray(x)) x = { v: x, t: 0 };          // 以前の形式
    if (!x || !Array.isArray(x.v)) return null;
    if (!Array.isArray(x.d)) x.d = x.v.map(function (c) { return c && x.t ? dayOf(new Date(x.t)) : ""; });
    return x;
  }
  var RENAMES = __RENAMES__;      // 問題文を直した問題：古い ID の記録を新しい ID（1問を分けたときは分けた問題のどれにも）に引き継ぐ（build.py の RENAMES）
  function merge(a, b) {          // 問題ごとに t の新しい方を採る（同じ時刻なら a）
    var out = {};
    [a, b].forEach(function (s) {
      Object.keys(s || {}).forEach(function (k) {
        var x = norm(s[k]);
        if (!x) return;
        if (!out[k] || (x.t || 0) > (out[k].t || 0)) out[k] = x;
        (RENAMES[k] || []).forEach(function (n) {   // 古い ID の記録は残したまま、新しい ID にも写す（新しい方が新しければそちら）
          if (!out[n] || (x.t || 0) > (out[n].t || 0)) out[n] = JSON.parse(JSON.stringify(x));
        });
      });
    });
    return out;
  }
  function lastDay(m) {           // 最後に印を付けた日（印がなければ ""）
    var last = "";
    if (m) m.v.forEach(function (c, i) { if (c && (m.d[i] || "") > last) last = m.d[i]; });
    return last;
  }
  function solvedOn(m, t) {       // その日に印を付けたか
    return !!m && m.v.some(function (c, i) { return c && m.d[i] === t; });
  }
  // 問題の ID（q:問題文）の短い印。入口ページはこれで問題を見分ける（FNV-1a 32bit を1文字ずつ。build.py の hid と同じ）
  function hid(s) {
    var h = 0x811c9dc5;
    for (var i = 0; i < s.length; i++) {
      var c = s.codePointAt(i);
      if (c > 0xffff) i++;
      h = Math.imul(h ^ c, 16777619) >>> 0;
    }
    return ("0000000" + h.toString(16)).slice(-8);
  }
  // 復習ラダー（DayFlow と同じ）：□の印を左から順に見て段階を決める
  //   初回○→◎（復習不要）、初回×→✖。×はどの段階からでも✖に戻る。○で1段進む（✖→△→○→◎）
  //   次の復習日：✖＝翌日、△＝3日後、○＝1週間後（最後に印を付けた日から）
  // 試験日（次の試験＝EXAMS のうち初日が今日以降で一番早いものの初日）があれば：最後の印が試験日の EXAM_FROM 日前より前で、
  //   次の復習日が試験日の EXAM_TO 日前より後（◎で次の復習日がないときも）の問題は、試験日の EXAM_FROM〜EXAM_TO 日前の
  //   どこか（問題ごとに散らす）に寄せる。直前の EXAM_TO 日はテキストを回すので空けておく
  var SR_DAYS = { 1: 1, 2: 3, 3: 7 }, SR_MARK = { 1: "✕", 2: "△", 3: "○", 4: "◎" };
  var EXAMS = __EXAMS__, EXAM_FROM = __EXAMFROM__, EXAM_TO = __EXAMTO__;
  function nextExam() {           // 次の試験（初日が今日以降で一番早いもの）。なければ null
    var t = today();
    for (var i = 0; i < EXAMS.length; i++) if (EXAMS[i].d >= t) return EXAMS[i];
    return null;
  }
  function ladder(m, id) {
    var st = 0, last = "", n = 0;
    if (m) m.v.forEach(function (c, i) {
      if (!c) return;
      n++;
      st = st === 0 ? (c === "o" ? 4 : 1) : (c === "x" ? 1 : Math.min(st + 1, 4));
      last = m.d[i] || today();
    });
    var due = st >= 1 && st <= 3 ? addDays(last, SR_DAYS[st]) : null, exam = false, ex = nextExam(), EXAM = ex ? ex.d : "";
    if (EXAM && n && last < addDays(EXAM, -EXAM_FROM) && (due === null || due > addDays(EXAM, -EXAM_TO))) {
      due = addDays(EXAM, -EXAM_FROM + parseInt(hid(id || ""), 16) % (EXAM_FROM - EXAM_TO + 1));
      exam = true;
    }
    return { stage: st, n: n, last: last, due: due, exam: exam };
  }
  // 今日の復習：復習日が今日以前の問題。1日の上限（cap。0＝なし）があれば、上限から今日すでに解いた数を引いた残りまでを、
  // 忘れていそうな順に選ぶ（残りは「復習待ち」で、次の日以降に回る）。並べ方はページ側でテキストの順のまま。
  //   覚えている確率は R＝0.9^(t/I)（t＝前回からの日数、I＝間隔）とみなせるので、t/I が大きいほど忘れていそう。同じならテキストの順
  // 今日すでに復習した問題（今日の印を除くと復習日が今日以前だった問題）は done に入れ、ページを開き直しても
  // 「今日の復習」の一覧に残す（印を付けると次の復習日が先に延びるので、そのままだと一覧から消えてしまうため）
  // list: [{ id, m }]（テキストの順）。戻り値 { pick: {id: true}, done: {id: true}, due: 期日が来た数, wait: 復習待ちの数,
  //   solved: 今日解いた数, doneN: 今日復習した数 }
  function beforeDay(m, t) {      // その日の印を除いた記録（その日に印を付ける前の状態）
    return m ? { v: m.v.map(function (c, i) { return m.d[i] === t ? "" : c; }), d: m.d } : m;
  }
  function pickToday(list, cap) {
    var t = today(), due = [], solved = 0, done = {}, doneN = 0;
    list.forEach(function (x, i) {
      var L = ladder(x.m, x.id);
      if (solvedOn(x.m, t)) {
        solved++;
        var B = ladder(beforeDay(x.m, t), x.id);
        if (B.due !== null && B.due <= t) { done[x.id] = true; doneN++; }
      }
      if (L.due !== null && L.due <= t)
        due.push({ id: x.id, i: i, r: daysBetween(L.last, t) / Math.max(1, daysBetween(L.last, L.due)) });
    });
    var slots = cap > 0 ? Math.max(0, cap - solved) : due.length, take = due;
    if (due.length > slots) take = due.slice().sort(function (a, b) { return b.r - a.r || a.i - b.i; }).slice(0, slots);
    var pick = {};
    take.forEach(function (x) { pick[x.id] = true; });
    return { pick: pick, done: done, due: due.length, wait: due.length - take.length, solved: solved, doneN: doneN };
  }
"""


def hid(s):
    """問題の ID の短い印（SR_JS の hid と同じ。FNV-1a 32bit を1文字ずつ）"""
    h = 0x811c9dc5
    for ch in s:
        h = ((h ^ ord(ch)) * 16777619) & 0xffffffff
    return f"{h:08x}"


# 問題文を直したとき、記録を引き継ぐ（古い問題文 → 新しい問題文。全科目共通）。
# 1問を分けたときは新しい問題文のリストにする（古い記録を分けた問題のどれにも写す）
RENAMES = {
    "議決権を有しない株主の例を3つ": "議決権を有しない株式の例を3つ",   # 企業法 No.40（2026-11-30）
    "材料副費の処理方法": ["材料副費のうち購入原価に算入するものは？",      # 管理会計論 No.11 を2問に分けた（2026-12-14）
                   "購入原価に算入しない材料副費の処理方法は？"],
    "製造間接費配賦計算の方法": ["製造間接費の配賦は、総括配賦と部門別配賦のどちらが原則か",   # 管理会計論 No.32 を2問に分けた（2026-12-14）
                      "製造間接費の配賦は、実際配賦と予定配賦のどちらが原則か"],
}

SUPA_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImJzcHlsa3ZlanVmcWluZ2x3ZmdhIiwicm9sZSI6ImFub24iLCJpYXQiOjE3Nzk1MDc5MTAsImV4cCI6MjA5NTA4MzkxMH0.L9yyNoOQQ_hsBPAyut32d3rdgvW1W2mGffHRK2ZaH8w'  # Supabase の公開用（anon）キー。DayFlow と同じ


def sr_js():
    return (SR_JS.replace("__DATEJS__", DATE_JS).replace("__KEY__", SUPA_KEY).replace("__EXAMS__", json.dumps([{"name": n, "d": a, "e": b} for n, a, b in EXAMS], ensure_ascii=False))
            .replace("__RENAMES__", json.dumps({"q:" + a: ["q:" + x for x in ([b] if isinstance(b, str) else b)]
                                                for a, b in RENAMES.items()}, ensure_ascii=False))
            .replace("__EXAMFROM__", str(EXAM_PULL[0])).replace("__EXAMTO__", str(EXAM_PULL[1])))


# ---------- web確認問題（一問一答を1問ずつ、web で） ----------
def load_web(sub):
    """問題データ（questions.csv など）を 編→章→節→問題 の木にする（回をまたいで同じ編・章・節はまとめる）。
    問題は {"lesson","no","page","q","a","adv","h","src","id"}（h＝ヒント（穴埋め）、src＝要点問題集の出典（問題集の問題番号）、
    id＝鍵付きの問題集の記録のキー（なければ No を使う）。なければ空）。
    頁が空欄の問題は直前の問題の頁を使う。鍵付きの問題集は頁を1問ずつ書くので、空欄は空欄のまま
    （要点問題集で、テキストの頁が分からず問題集の解説をもとにした問題など）。"""
    root = []
    lessons = []
    h1 = h2 = h3 = None
    page = ""
    lesson = ""
    if not csv_path(sub).exists():
        return root, lessons
    with open(csv_path(sub), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            t = r["type"]
            if t == "lesson":
                lesson = r["question"]; lessons.append(lesson)
            elif t == "h1":
                h1 = next((n for n in root if n["title"] == r["question"]), None)
                if not h1:
                    h1 = {"title": r["question"], "children": [], "qs": []}; root.append(h1)
                h2 = h3 = None
            elif t == "h2":
                h2 = next((n for n in h1["children"] if n["title"] == r["question"]), None)
                if not h2:
                    h2 = {"title": r["question"], "children": [], "qs": []}; h1["children"].append(h2)
                h3 = None
            elif t == "h3":
                par = h2 or h1
                h3 = next((n for n in par["children"] if n["title"] == r["question"]), None)
                if not h3:
                    h3 = {"title": r["question"], "children": [], "qs": []}; par["children"].append(h3)
            elif t == "q":
                page = (r["page"] or "").strip() or ("" if sub.get("lock") else page)
                (h3 or h2 or h1)["qs"].append({"lesson": lesson, "no": r["no"], "page": page, "q": r["question"],
                                         "a": r["answer"], "adv": (r.get("level") or "").strip() == "上",
                                         "h": (r.get("hint") or "").strip(), "src": (r.get("src") or "").strip(),
                                         "id": (r.get("id") or "").strip()})
    return root, lessons


def web_count(n):
    return len(n["qs"]) + sum(web_count(c) for c in n["children"])


def web_ids(nodes, sub):
    """問題の ID（ふつうは q:問題文、鍵付きは n:No）を、ページに並ぶ順（テキストの順）に"""
    out = []
    for n in nodes:
        out += [qid(sub, q) for q in n["qs"]]
        out += web_ids(n["children"], sub)
    return out


def web_qs(nodes):
    """木の中の問題を、ページに並ぶ順に"""
    out = []
    for n in nodes:
        out += n["qs"]
        out += web_qs(n["children"])
    return out


SRC_RE = re.compile(r"(確認|短答|論文)\s*([0-9０-９][0-9０-９A-Za-z\-ー－‐]*)")


def src_refs(src):
    """要点問題集の出典（例: 「短答1-3、確認2-1、論文1」。論文＝論文問題集の問題番号。カバーの確かめには使わない）を [("短答", "1-3"), ("確認", "2-1")] に"""
    return [(a, unicodedata.normalize("NFKC", b).replace("ー", "-").replace("‐", "-")) for a, b in SRC_RE.findall(src)]


def web_nodes(nodes, sub, lv=1, parent=""):
    """lv1＝編、lv2＝章、lv3＝節。parent は1つ上の見出し（節の data-key を章ごとに分けるため）"""
    out = []
    for n in nodes:
        qs = []
        for q in n["qs"]:
            adv = '<span class="adv">上級</span>' if q["adv"] else ""
            pg = f'<span class="pg">{html.escape(q["page"])}</span>' if q["page"] else ""
            # ヒント（穴埋め）：問題の下の「ヒント」ボタンで開く（答えは開かない）。思い出せないときだけ見る。
            # 行の右端の「1文字目」で、空欄の左端に答えの1文字目を出す（最初は出さない。ヒントが閉じていれば、いっしょに開く）。
            # 空欄をタップすると、その空欄の答えが赤字で出る（もう一度タップで隠す）。
            # ヒントを開くと、その下にも判定ボタン（答えの下のボタンを写したもの）が出る。ページの JS が置くので、ここでは作らない
            hint = ""
            if q["h"]:
                ans = hint_blanks(q["h"], q["a"])
                if ans is None:
                    print(f"注意: {sub['name']} {set_name(sub)} No.{q['no']} のヒントは、空欄の答え（1文字目・タップ）を出せません"
                          "（空欄のすぐ前後の文を、答えの文に揃えてください）")
                fb = '<button type="button" class="fbtn" aria-pressed="false">1文字目</button>' if ans else ""
                hint = (f'<div class="hrow"><button type="button" class="hbtn" aria-expanded="false">ヒント</button>{fb}</div>'
                        f'<div class="hint" hidden>{hint_html(q["h"], ans)}</div>')
            # 要点問題集の出典（どの問題を解くための要点か）。同じ問題集が続くところはまとめる（短答 56・57・58）
            groups = []
            for a, b in src_refs(q["src"]):
                if groups and groups[-1][0] == a:
                    groups[-1][1].append(b)
                else:
                    groups.append((a, [b]))
            src = "　".join(f"{a} {'・'.join(bs)}" for a, bs in groups)
            src = f'<span class="src">{html.escape(src)}</span>' if src else ""
            qs.append(f'<details class="q" data-l="{html.escape(q["lesson"])}"><summary><div class="qm">'
                      f'<span class="ck" data-id="{html.escape(qid(sub, q))}"><i></i><i></i><i></i></span>'
                      f'<span class="no">No.{html.escape(q["no"])}</span>{pg}{adv}{src}<span class="lad"></span></div>'
                      f'<div class="qt">{qhtml(q["q"])}</div>{hint}</summary><div class="ans"><div class="atext">{q["a"]}</div>'
                      '<div class="judge"><button class="jx" data-r="x">× できなかった</button>'
                      '<button class="jo" data-r="o">○ できた</button>'
                      '<button class="jundo" data-r="">最後の印を消す</button></div></div></details>')
        inner = "".join(qs) + web_nodes(n["children"], sub, lv + 1, n["title"])
        # 「第0編　入門生の…」の「第0編」は金色にする（狭い画面では全角スペースのところで折り返す）
        num, sp, rest = n["title"].partition("　")
        title = f'<span class="tn">{html.escape(num)}</span>{sp}{html.escape(rest)}' if sp else html.escape(n["title"])
        # .hm＝その編・章の◎の数、.hbar＝編の◎の割合の金の線（どちらも画面側で入れる）
        bar = '<i class="hbar"></i>' if lv == 1 else ''
        # 開いている見出しの記録用のキー（節は「1.　総説」のような同じ名前が別の章にも出うるので、章の名前も付ける）
        key = n["title"] if lv <= 2 else f'{parent}/{n["title"]}'
        out.append(f'<details class="h lv{lv}" data-key="h:{html.escape(key)}"><summary class="hd">'
                   f'<span class="t">{title}</span><span class="hcnt"><span class="hm"></span><span class="hn">{web_count(n)}</span>問</span>{bar}</summary>'
                   f'<div class="in">{inner}</div></details>')
    return "".join(out)


WEB_HTML = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Cache-Control" content="no-cache">
<meta name="theme-color" content="#1b2644">
<title>__NAME__ __SET__</title>
__FONTS__
<script>
  // 文字の設定（タイトル・問題部分それぞれ s/a/c/d）と○の日付の表示を、描画の前に反映する
  try {
    document.documentElement.dataset.tf = localStorage.getItem("kigyoho-font-title") || "a";
    document.documentElement.dataset.qf = localStorage.getItem("kigyoho-font-q") || "a";
    document.documentElement.dataset.sd = localStorage.getItem("kigyoho-show-date") || "on";
    document.documentElement.dataset.cap = localStorage.getItem("kigyoho-daily-cap") || "0";
  } catch (e) {
    document.documentElement.dataset.tf = document.documentElement.dataset.qf = "a";
    document.documentElement.dataset.sd = "on";
    document.documentElement.dataset.cap = "0";
  }
</script>
<style>
__BASE__
  body { padding-bottom: 56px; }
  /* ---- 表紙：戻る・設定・タイトル・進み具合 ---- */
  .cover { padding: 12px 0 18px; }
  .top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
__BACKCSS__
  #setBtn { width: 40px; height: 40px; border-radius: 50%; border: 1px solid rgba(246, 239, 223, .3);
    background: rgba(255, 255, 255, .05); color: var(--cream); cursor: pointer;
    display: flex; align-items: center; justify-content: center; padding: 0; }
  h1 { font-size: 29px; font-weight: 700; color: #f8f2e4; margin: 0; letter-spacing: .06em; line-height: 1.3; }
  h1 em { font-family: var(--serif-en); font-style: italic; font-weight: 500; font-size: 1.15em;
    letter-spacing: 0; margin-right: .08em; color: var(--gold-l); }
  h1 .eb { display: block; font-size: 15px; margin-bottom: 2px; }
  h1 .nw { white-space: nowrap; }  /* 科目名が長くて1行に入らないときは、問題集の名前の前で折り返す（「財務会計論／短答要点問題集」） */
  .prog { margin-top: 16px; display: grid; grid-template-columns: 74px 1fr; grid-template-areas: "ring pm" "pa pa";
    gap: 14px 14px; align-items: center; padding: 14px 14px 12px; border-radius: 16px;
    background: rgba(255, 255, 255, .055); border: 1px solid rgba(220, 192, 138, .25); }
  .ring { grid-area: ring; position: relative; width: 74px; height: 74px; }
  .ring svg { display: block; width: 100%; height: 100%; transform: rotate(-90deg); }
  .ring circle { fill: none; stroke-width: 6; }
  .ring .tr { stroke: rgba(255, 255, 255, .13); }
  .ring .fg { stroke: url(#gold); stroke-linecap: round; stroke-dasharray: 169.65; stroke-dashoffset: 169.65;
    transition: stroke-dashoffset .9s cubic-bezier(.25, .8, .25, 1); }
  .pct { position: absolute; inset: 0; display: grid; place-items: center;
    font-family: var(--serif-en); font-weight: 600; font-size: 14px; color: #f8f2e4; }
  .pct b { font-size: 27px; font-weight: 600; line-height: 1; }
  .pm { grid-area: pm; min-width: 0; }
  .pt { display: flex; align-items: baseline; flex-wrap: wrap; gap: 0 8px; font-size: 13px; color: rgba(246, 239, 223, .82); }
  .pt b { font-family: var(--serif-en); font-size: 30px; font-weight: 600; color: #f8f2e4; line-height: 1; }
  .seg { display: flex; height: 7px; border-radius: 4px; background: rgba(255, 255, 255, .13); overflow: hidden; margin: 9px 0 8px; }
  .seg i { display: block; height: 100%; width: 0; transition: width .7s cubic-bezier(.25, .8, .25, 1); }
  .seg .s4 { background: #6fc79a; } .seg .s3 { background: #86aee6; } .seg .s2 { background: #e6bb5e; } .seg .s1 { background: #ec8676; }
  .lg { display: flex; flex-wrap: wrap; gap: 2px 12px; font-size: 12px; color: rgba(246, 239, 223, .78); }
  .lg span { white-space: nowrap; }
  .lg b { font-weight: 700; color: #f8f2e4; margin-left: 3px; }
  .lg .s4 { color: #92d9b3; } .lg .s3 { color: #a6c4ee; } .lg .s2 { color: #efcb7f; } .lg .s1 { color: #f2a397; }
  .pa { grid-area: pa; display: flex; align-items: center; gap: 14px; }
  .today { flex: 1; display: flex; align-items: center; justify-content: space-between; gap: 10px; cursor: pointer;
    font: inherit; color: var(--cream); background: rgba(255, 255, 255, .04); border: 1px solid rgba(220, 192, 138, .55);
    border-radius: 12px; padding: 9px 14px; min-height: 46px; text-align: left; }
  .today .tl { font-size: 14px; font-weight: 700; letter-spacing: .04em; }
  .today .tl small { display: block; font-size: 11px; font-weight: 400; letter-spacing: 0; opacity: .85; margin-top: 1px; }
  .today .tl small:empty { display: none; }
  .today .tv { font-size: 13px; font-weight: 700; white-space: nowrap; }
  .today .tv b { font-family: var(--serif-en); font-size: 25px; font-weight: 600; line-height: 1; margin-right: 2px; }
  .today.has { color: #1b2644; border-color: transparent; background: linear-gradient(135deg, #efd8a2 0%, #d0a865 100%);
    box-shadow: 0 6px 18px rgba(0, 0, 0, .18); }
  .today[aria-pressed=true] { outline: 2px solid #f8f2e4; outline-offset: 2px; }
  .today:disabled { cursor: default; color: var(--cream); opacity: 1; }
  .today.done .tv { color: var(--gold-l); }
  .solved { font-size: 12px; color: rgba(246, 239, 223, .78); white-space: nowrap; text-align: center; line-height: 1.3; }
  .solved b { display: block; font-family: var(--serif-en); font-size: 25px; font-weight: 600; color: #f8f2e4; line-height: 1; }
  @media (min-width: 640px) {
    .cover { padding-bottom: 22px; }
    h1 { font-size: 34px; }
    .prog { grid-template-columns: 82px 1fr 240px; grid-template-areas: "ring pm pa"; gap: 18px; padding: 16px 18px; }
    .ring { width: 82px; height: 82px; }
  }
  /* ---- 絞り込み・回・すべて開く ---- */
  .tools { padding: 16px 0 4px; }
  .frow { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
  .frow .lb { font-size: 13px; color: var(--ink2); min-width: 4.5em; letter-spacing: .04em; }
__SELCSS__
  .perw { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; color: var(--ink); }
  .perw[hidden] { display: none; }
  #cnt { font-size: 13px; font-weight: 700; color: var(--gold-d); }
  #cnt:empty { display: none; }
  .oc { margin-left: auto; display: flex; gap: 6px; }
  .oc button { font: inherit; font-size: 13px; padding: 7px 10px; border-radius: 999px; cursor: pointer;
    border: 1px solid var(--line2); background: transparent; color: var(--ink2); }
  /* ---- 編・章 ---- */
  summary { list-style: none; cursor: pointer; }
  summary::-webkit-details-marker { display: none; }
  .hd { position: relative; display: flex; align-items: baseline; gap: 10px; padding: 12px 14px; color: var(--ink); }
  .hd::before { content: "▸"; font-family: var(--sans); color: var(--gold); font-size: 12px; width: 12px; flex: none; transition: transform .15s; }
  details[open] > .hd::before { transform: rotate(90deg); }
  .t { flex: 1; letter-spacing: .04em; line-height: 1.5; }
  .lv1 > .hd .t, .lv2 > .hd .t { word-break: keep-all; overflow-wrap: anywhere; }   /* 編・章は全角スペースのところで折り返す */
  .tn { color: var(--gold-d); }
  .hcnt { color: var(--mute); font-size: 12px; font-weight: 400; font-family: var(--sans); white-space: nowrap; }
  .hm { color: var(--green); font-weight: 700; }
  .hbar { position: absolute; left: 0; bottom: 0; height: 2px; width: 0; border-radius: 0 2px 2px 0;
    background: linear-gradient(90deg, #e3c88f, #b8904f); transition: width .7s cubic-bezier(.25, .8, .25, 1); }
  details.lv1 { background: var(--card); border: 1px solid var(--line); border-radius: 16px; margin-bottom: 14px;
    overflow: hidden; box-shadow: var(--shadow); }
  .lv1 > .hd { font-size: 17px; padding: 15px 16px; }
  .lv1 > .in { border-top: 1px solid var(--line); padding: 6px 0 10px; }
  .lv2 > .hd { font-size: 16px; padding: 13px 14px 7px; }
  .lv3 > .hd { font-size: 15px; padding: 11px 12px 6px; gap: 8px; }   /* 節（1. 機関総説 など） */
  .lv3 > .hd::before { font-size: 11px; width: 11px; }
  .in .in { margin-left: 12px; border-left: 1px solid var(--line2); }
  /* ---- 1問 ---- */
  details.q { margin: 8px 10px; border: 1px solid var(--line); border-radius: 12px; background: #fff;
    transition: border-color .2s, box-shadow .2s; }
  details.q[open] { border-color: var(--line2); box-shadow: 0 6px 22px rgba(27, 38, 68, .08); }
  details.q > summary { padding: 10px 12px 12px; }
  .qm { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-family: var(--sans); }
  .no { font-weight: 700; color: var(--ink); font-size: 13px; letter-spacing: .02em; }
  .pg { color: var(--mute); font-size: 12px; }
  .adv { font-size: 11px; color: var(--cream); background: var(--ink); border-radius: 9px; padding: 1px 8px; letter-spacing: .06em; }
  .lad { margin-left: auto; font-size: 12px; font-weight: 700; border-radius: 999px; padding: 3px 10px; white-space: nowrap; }
  .lad:empty { display: none; }
  .lad.s1 { color: var(--red); background: #fbeae7; }
  .lad.s2 { color: var(--amber); background: #faf0d5; }
  .lad.s3 { color: var(--blue); background: #e7eff9; }
  .lad.s4 { color: var(--green); background: #e4f2ea; }
  .lad.due { color: #fff; background: linear-gradient(135deg, #c8473b, #a82b22); }
  .qt { margin-top: 9px; color: var(--ink); font-size: 16px; line-height: 1.75; letter-spacing: .02em; }
  .ans { padding: 0 10px 14px; }
  .atext { color: var(--red); font-size: 15px; line-height: 1.9; letter-spacing: .02em; background: var(--tint);
    border-radius: 10px; padding: 12px 12px 12px 13px; border-left: 3px solid rgba(179, 51, 42, .35); }
  .atext b { color: var(--red-d); background: linear-gradient(transparent 64%, rgba(240, 196, 92, .34) 64%); }
  /* 答えの中の図（テキストの図・表を表の形で描く。th＝見出しのセル、.x＝枠のない空き、.a＝矢印） */
  .atext table.fig { width: 100%; border-collapse: collapse; table-layout: fixed; margin: 8px 0 6px; font-size: 13px; line-height: 1.5;
    letter-spacing: 0; }
  .atext table.fig td, .atext table.fig th { border: 1px solid #e6c7c0; background: #fffdfa; padding: 4px 4px; text-align: center;
    vertical-align: middle; font-weight: 400; }
  .atext table.fig th { background: #f7e8e3; font-weight: 700; color: var(--red-d); }
  .atext table.fig td.x, .atext table.fig td.a { border: none; background: none; }
  @media (max-width: 639px) { .atext table.fig { font-size: 12px; } .atext table.fig td, .atext table.fig th { padding: 3px 2px; } }
  /* ヒント（穴埋め）：問題の下の「ヒント」で開く（答えは開かない）。答え（赤）と分けて紺の字・金の線。空欄（＿＿）は濃い金 */
  /* 「ヒント」とその右の「1文字目」（空欄の左端に答えの1文字目を出す。押している間は金の地） */
  .hrow { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
  .hrow[hidden] { display: none; }
  .hbtn, .fbtn { display: inline-flex; align-items: center; gap: 7px; font: inherit; font-family: var(--sans);
    font-size: 13px; font-weight: 700; letter-spacing: .06em; color: var(--gold-d); background: var(--card);
    border: 1px solid rgba(163, 125, 69, .55); border-radius: 999px; padding: 6px 14px 6px 13px; cursor: pointer; }
  .fbtn { margin-left: auto; padding: 6px 14px; }   /* 「1文字目」は行の右端 */
  .hbtn::after { content: ""; width: 6px; height: 6px; border-right: 1.5px solid currentColor; border-bottom: 1.5px solid currentColor;
    transform: translateY(-2px) rotate(45deg); transition: transform .25s; }
  .hbtn.on, .fbtn.on { color: var(--cream); background: var(--gold-d); border-color: var(--gold-d); }
  .hbtn.on::after { transform: translateY(1px) rotate(-135deg); }
  .hbtn[hidden], .fbtn[hidden] { display: none; }
  .hint { box-sizing: border-box; margin-top: 10px; color: var(--ink); font-size: 15px; line-height: 1.9; letter-spacing: .02em;
    background: #faf6ec; border-radius: 10px; padding: 12px 12px 12px 13px; border-left: 3px solid rgba(163, 125, 69, .55); }
  .hint[hidden] { display: none; }
  /* 空欄は1本の金の下線にする（明朝の＿は切れて見えるので、字は隠して幅だけ使う。行末で割れない） */
  .hint .bl { display: inline-block; margin: 0 .1em; padding: 0 .14em; line-height: 1.2; color: transparent;
    border-bottom: 1.5px solid var(--gold-d); white-space: nowrap; }
  /* 答えのある空欄（.ba）：＿＿ の代わりに答えの字を見えない色で入れて、空欄の長さを答えの長さに揃える。
     1文字目を出しても（.fc）答えを出しても（.rv）色が変わるだけで、大きさは変わらない。長い空欄はふつうの文と同じように折り返す。
     字の太さは、答えを出したときの太字のまま。押しやすいように押せる範囲を上に少し広げる（padding-top は行の高さを変えない） */
  .hint .bl.ba { display: inline; white-space: normal; font-weight: 700; padding-top: .3em; cursor: pointer; transition: color .25s; }
  .hint .bl.ba .f { transition: color .25s; }
  .hint.fc .bl.ba .f { color: var(--ink); }                       /* 1文字目：空欄の頭の字だけ紺の太字で見せる */
  .hint .bl.ba.rv, .hint .bl.ba.rv .f { color: var(--red-d); }   /* タップ：その空欄の答えを濃い赤の太字で見せる */
  @media (prefers-reduced-motion: reduce) { .hbtn::after, .hint .bl.ba, .hint .bl.ba .f { transition: none; } }
  @media (min-width: 640px) {
    .hint { font-size: 16px; padding: 14px 18px; }
    .lv1 > .hd { font-size: 19px; padding: 16px 20px; }
    .lv2 > .hd { font-size: 17px; }
    .lv3 > .hd { font-size: 16px; }
    .in .in { margin-left: 16px; }
    details.q { margin: 10px 16px; }
    .ans { padding: 0 12px 14px; }
    .qt { font-size: 17px; }
    .atext { font-size: 16px; padding: 14px 18px; }
    .atext table.fig { font-size: 14px; }
  }
  /* 要点問題集の出典（どの問題を解くための要点か） */
  .src { font-size: 12px; color: var(--mute); letter-spacing: .02em; }
__LOCKCSS__
  /* 判定ボタン（印はここでだけ付ける。□は表示だけ） */
  .judge { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 12px; font-family: var(--sans); }
  .judge button { font: inherit; font-size: 15px; font-weight: 700; min-height: 46px; border-radius: 12px;
    cursor: pointer; border: 1.5px solid; transition: transform .1s; }
  .judge button:active { transform: scale(.97); }
  .judge .jo { color: var(--green); border-color: rgba(44, 122, 82, .5); background: #f0f8f3; }
  .judge .jx { color: var(--red); border-color: rgba(179, 51, 42, .45); background: #fdf1ef; }
  .judge .jundo { grid-column: 1 / -1; justify-self: end; min-height: 0; font-size: 12px; font-weight: 400;
    color: var(--mute); border: 0; background: none; padding: 4px 2px; text-decoration: underline; }
  .judge .jundo[hidden] { display: none; }
  .judge[hidden] { display: none; }   /* ヒントの下の判定ボタン（.hj。ヒントが開いていて、答えが閉じているときだけ出す） */
  @media (min-width: 640px) { .judge { grid-template-columns: 180px 180px 1fr; } .judge .jundo { grid-column: auto; } }
  .ans { box-sizing: border-box; overflow: hidden; }
  .in { box-sizing: border-box; overflow: hidden; }   /* overflow で中の余白の計算を開閉アニメと揃える */
  /* 閉じている編・章・問題の中身は確実に消す（Safari で閉じた中身が場所だけ取るのを防ぐ） */
  details:not([open]) > .in, details:not([open]) > .ans { display: none; }
  #none { color: var(--mute); text-align: center; padding: 28px 0; letter-spacing: .06em; }
  #none::before, #none::after { content: "—"; color: var(--gold); margin: 0 .6em; }
  .hide { display: none !important; }
  #syncStatus { font-size: 12px; color: var(--red); margin: 0 0 12px; }
  /* チェック□□□ */
  .ck { display: flex; gap: 4px; flex: none; }
  .ck i { position: relative; width: 24px; height: 24px; box-sizing: border-box; border: 1.5px solid #bdb5a6; border-radius: 6px;
    background: #fff; font-style: normal; font-weight: 700; font-size: 16px; line-height: 21px; text-align: center; }
  .ck i.x { color: var(--red); border-color: var(--red); background: #fcefed; }
  .ck i.o { color: var(--green); border-color: var(--green); background: #eef7f2; }
  .ck i.x::after { content: "×"; }
  .ck i.o::after { content: "○"; }
  /* 印を付けた日（設定で表示・非表示） */
  [data-sd=on] .ck i[data-d]::before { content: attr(data-d); position: absolute; top: 100%; left: 50%;
    transform: translateX(-50%); margin-top: 3px; font-size: 10px; font-weight: 400; line-height: 1;
    color: var(--green); white-space: nowrap; font-family: var(--sans); }
  [data-sd=on] .ck i.x[data-d]::before { color: var(--red); }
  [data-sd=on] .ck.hasd { margin-bottom: 13px; }
  /* 印を付けたときの小さな動き（「視差効果を減らす」がオンなら動かさない） */
  @keyframes pop { 0% { transform: scale(.5); } 55% { transform: scale(1.22); } 100% { transform: scale(1); } }
  @keyframes glow { 0% { box-shadow: 0 0 0 0 rgba(220, 192, 138, 0); } 25% { box-shadow: 0 0 0 5px rgba(220, 192, 138, .6); }
    100% { box-shadow: 0 0 0 14px rgba(220, 192, 138, 0); } }
  .pop { animation: pop .45s cubic-bezier(.3, 1.4, .5, 1); }
  details.q.glow { animation: glow 1.1s ease-out; }
  @media (prefers-reduced-motion: reduce) {
    .pop, details.q.glow { animation: none; }
    .ring .fg, .seg i, .hbar { transition: none; }
  }
  /* 文字の設定（問題部分）：s＝標準（端末のゴシック）、a＝上品な明朝、c＝手書き風、d＝クラシックな明朝 */
  [data-qf=a] #tree, [data-qf=a] #tCard { font-family: "Shippori Mincho", "Hiragino Mincho ProN", serif; font-weight: 500; }
  [data-qf=c] #tree, [data-qf=c] #tCard { font-family: "Klee One", serif; }
  [data-qf=d] #tree, [data-qf=d] #tCard { font-family: "Zen Old Mincho", "Hiragino Mincho ProN", serif; }
  #tree .hd .t, #tree .qt, #tree b, #tCard .qt, #tCard b { font-weight: 700; }
  [data-qf=c] #tree .hd .t, [data-qf=c] #tree .qt, [data-qf=c] #tree b, [data-qf=c] #tCard .qt, [data-qf=c] #tCard b { font-weight: 600; }
  #tCard .tmeta { font-family: var(--sans); font-weight: 400; }
  /* ---- 設定画面 ---- */
  #setting { position: fixed; inset: 0; background: rgba(16, 23, 44, .45); z-index: 10;
    display: flex; align-items: flex-start; justify-content: center; padding: 56px 16px; overflow-y: auto; }
  #setting[hidden] { display: none; }
  .sheet { background: var(--card); border-radius: 18px; width: 100%; max-width: 520px; padding: 6px 20px 20px;
    box-shadow: 0 20px 60px rgba(10, 16, 34, .35); border: 1px solid var(--line); box-sizing: border-box; }
  .sh { display: flex; align-items: center; justify-content: space-between; font-size: 20px; font-weight: 700;
    color: var(--ink); padding: 12px 0 10px; border-bottom: 1px solid var(--line); letter-spacing: .08em; }
  #setClose, #tClose { font-size: 26px; line-height: 1; border: 0; background: none; color: var(--mute); cursor: pointer; padding: 4px 6px; }
  .sec { margin-top: 16px; }
  .sec .lb { font-size: 13px; color: var(--ink2); margin-bottom: 8px; letter-spacing: .04em; }
  .sec button { font-size: 16px; padding: 8px 15px; border-radius: 999px; border: 1px solid var(--line2);
    background: #fff; color: var(--ink); cursor: pointer; margin: 0 6px 8px 0; }
  .sec button.on { background: var(--navy); color: var(--cream); border-color: var(--navy); }
  .sec [data-f=s] { font-weight: 700; }
  .sec [data-f=a] { font-family: "Shippori Mincho", serif; font-weight: 700; }
  .sec [data-f=c] { font-family: "Klee One", serif; font-weight: 600; }
  .sec [data-f=d] { font-family: "Zen Old Mincho", serif; font-weight: 700; }
  .sec .note { margin: 0; font-size: 12.5px; line-height: 1.7; color: var(--ink2); }
  .syncbox { background: var(--tint); border: 1px solid var(--line); border-radius: 12px; padding: 10px 12px; font-size: 14px; color: var(--ink); }
  .syncbox .st { font-weight: 700; color: var(--green); }
  .syncbox .st.bad { color: var(--red); }
  .syncbox .st.wait { color: var(--mute); }
  .syncbox .sub { font-size: 12px; color: var(--ink2); margin-top: 4px; line-height: 1.6; }
  #syncNow { margin-top: 10px; }
  /* ---- テスト（ばらばらの順で1問ずつ） ---- */
  .tbtn { font: inherit; font-size: 13px; font-weight: 700; padding: 7px 14px; border-radius: 999px; cursor: pointer;
    border: 1px solid rgba(163, 125, 69, .6); color: var(--gold-d); background: var(--card); letter-spacing: .04em; }
  #test { position: fixed; inset: 0; background: rgba(16, 23, 44, .55); z-index: 11;
    display: flex; align-items: flex-start; justify-content: center; padding: 32px 16px; overflow-y: auto; }
  #test[hidden] { display: none; }
  .tsheet { max-width: 640px; padding-bottom: 22px; }
  .tprog { margin-left: auto; margin-right: 10px; font-family: var(--serif-en); font-size: 20px; font-weight: 600; color: var(--gold-d); }
  .tlead { margin-top: 14px; }
  .tmeta { margin-top: 16px; }
  .tles { margin-left: auto; font-size: 12px; color: var(--mute); }
  #tCard .qt { font-size: 17px; margin: 10px 0 16px; }
  #tCard .atext { margin-top: 2px; }
  #tCard .hrow { margin: 0 0 10px; }
  #tCard .hint { margin: 0 0 12px; }
  #tCard .hj { margin: 0 0 12px; }
  .tbig { display: block; width: 100%; min-height: 48px; margin-top: 6px; font: inherit; font-size: 15px; font-weight: 700;
    letter-spacing: .06em; color: var(--cream); background: var(--navy); border: 0; border-radius: 12px; cursor: pointer; }
  .tbig[hidden] { display: none; }
  .tsum { display: flex; justify-content: center; gap: 36px; margin: 22px 0 6px; font-size: 18px; font-weight: 700; }
  .tsum b { font-family: var(--serif-en); font-size: 44px; font-weight: 600; margin-left: 6px; }
  .tsum .o { color: var(--green); } .tsum .x { color: var(--red); }
  #tEnd .note { text-align: center; margin: 4px 0 16px; }
</style>
</head>
<body>
<header class="cover">
  <div class="wrap">
    <div class="top">
      <a class="back" href="./">‹ 戻る</a>
      <button id="setBtn" aria-label="設定"><svg viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg></button>
    </div>
    <h1 class="disp"><span class="eb">__EN__ · __SETEN__</span>__NAME__ <span class="nw">__SETH__</span></h1>
    <section class="prog" aria-label="進み具合">
      <div class="ring" aria-hidden="true">
        <svg viewBox="0 0 64 64"><defs><linearGradient id="gold" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f0d9a3"/><stop offset="1" stop-color="#b98f4e"/></linearGradient></defs>
          <circle class="tr" cx="32" cy="32" r="27"/><circle class="fg" id="pgRing" cx="32" cy="32" r="27"/></svg>
        <span class="pct"><span><b id="pgPct">0</b>%</span></span>
      </div>
      <div class="pm">
        <div class="pt"><span><span id="pgScope">全回</span>の習得（◎）</span><span><b id="pgDone">0</b> / <span id="pgAll">0</span>問</span></div>
        <div class="seg" aria-hidden="true"><i class="s4"></i><i class="s3"></i><i class="s2"></i><i class="s1"></i></div>
        <div class="lg" id="pgLg"><span class="s4">◎<b>0</b></span><span class="s3">○<b>0</b></span><span class="s2">△<b>0</b></span><span class="s1">✕<b>0</b></span><span>未着手<b>0</b></span></div>
      </div>
      <div class="pa">
        <button class="today" id="pgToday" aria-pressed="false"><span class="tl">今日の復習<small id="pgWait"></small></span><span class="tv" id="pgDue"></span></button>
        <div class="solved">今日解いた<b id="pgSolved">0</b></div>
      </div>
    </section>
  </div>
</header>
<main class="wrap">
  <div class="tools" id="tools">
    <div class="frow">
      <span class="lb">絞り込み</span>
      <span class="sel"><select id="fMode" aria-label="絞り込み">
        <option value="all">すべて</option><option value="today">今日の復習</option><option value="todo">今日の復習（まだの問題）</option>
        <option value="x1">×1つ以上</option><option value="x2">×2つ以上</option><option value="x3">×3つ以上</option>
        <option value="old">最終復習が…</option>
      </select></span>
      <span id="perWrap" class="perw" hidden>
        <span class="sel"><select id="oldPer" aria-label="期間">
          <option value="d3">3日</option><option value="d7">1週間</option><option value="d14">2週間</option>
          <option value="m1" selected>1ヶ月</option><option value="m2">2ヶ月</option><option value="m3">3ヶ月</option>
        </select></span>以上前</span>
      <span class="oc"><button id="testBtn" class="tbtn">テスト ›</button></span>
    </div>
    <div class="frow">
      <span class="lb">回</span>
      <span class="sel"><select id="fLes" aria-label="回">
        <option value="">全回</option>
__LESSONS__
      </select></span>
      <span id="cnt"></span>
      <span class="oc"><button id="openAll">すべて開く</button><button id="closeAll">すべて閉じる</button></span>
    </div>
  </div>
  <p id="syncStatus" hidden></p>
  <div id="tree">
__TREE__
  </div>
__LOCK__
  <p id="none" hidden>該当する問題はありません</p>
</main>
<div id="setting" hidden>
  <div class="sheet" role="dialog" aria-label="設定">
    <div class="sh"><span class="disp">設定</span><button id="setClose" aria-label="閉じる">×</button></div>
    <div class="sec" data-k="kigyoho-font-title" data-attr="tf"><div class="lb">タイトルの文字</div>
      <button data-f="s">標準</button><button data-f="a">上品な明朝</button><button data-f="c">手書き風</button><button data-f="d">クラシック明朝</button></div>
    <div class="sec" data-k="kigyoho-font-q" data-attr="qf"><div class="lb">問題の文字</div>
      <button data-f="s">標準</button><button data-f="a">上品な明朝</button><button data-f="c">手書き風</button><button data-f="d">クラシック明朝</button></div>
    <div class="sec" data-k="kigyoho-show-date" data-attr="sd"><div class="lb">印を付けた日</div>
      <button data-f="on">表示する</button><button data-f="off">表示しない</button></div>
    <div class="sec" data-k="kigyoho-daily-cap" data-attr="cap"><div class="lb">1日の復習の上限（科目ごと）</div>
      <button data-f="0">なし</button><button data-f="30">30問</button><button data-f="50">50問</button><button data-f="80">80問</button><button data-f="100">100問</button>
      <p class="note">上限を超えた日は、忘れていそうな問題から上限まで「今日の復習」に出します（並びはテキストの順のまま）。残りは「復習待ち」で、次の日以降に回ります。今日解いた問題も数に入ります。</p></div>
    <div class="sec"><div class="lb">試験日</div><p class="note" id="examNote"></p></div>
    <div class="sec"><div class="lb">□の記録の同期</div>
      <div class="syncbox"><div class="st" id="syncSt">確認中…</div><div class="sub" id="syncSub"></div></div>
      <button id="syncNow">今すぐ同期</button></div>
  </div>
</div>
<div id="test" hidden>
  <div class="sheet tsheet" role="dialog" aria-label="テスト">
    <div class="sh"><span class="disp">テスト</span><span class="tprog" id="tProg"></span><button id="tClose" aria-label="閉じる">×</button></div>
    <div id="tStart">
      <p class="note tlead">いまの絞り込み・回の問題を、ばらばらの順で1問ずつ出します。<br>× の問題は、明日の復習に入ります。○ は、今日の復習の問題と、まだ解いていない問題のときだけ記録します（先の復習の予定は変えません）。</p>
      <div class="sec"><div class="lb">出す数（<b id="tPool">0</b>問の中から）</div>
        <button data-n="10">10問</button><button data-n="20">20問</button><button data-n="50">50問</button><button data-n="0">全部</button></div>
    </div>
    <div id="tCard" hidden>
      <div class="qm tmeta"><span class="no" id="tNo"></span><span class="pg" id="tPg"></span><span class="adv" id="tAdv" hidden>上級</span><span class="tles" id="tLes"></span></div>
      <div class="qt" id="tQ"></div>
      <div class="hrow" id="tHRow" hidden><button type="button" class="hbtn" id="tHintBtn" aria-expanded="false">ヒント</button><button
        type="button" class="fbtn" id="tFcBtn" aria-pressed="false" hidden>1文字目</button></div>
      <div class="hint" id="tHint" hidden></div>
      <div class="judge hj" id="tHJ" hidden><button class="jx" data-tr="x">× できなかった</button><button class="jo" data-tr="o">○ できた</button></div>
      <button class="tbig" id="tShow">答えを見る</button>
      <div id="tAns" hidden>
        <div class="atext" id="tA"></div>
        <div class="judge"><button class="jx" data-tr="x">× できなかった</button><button class="jo" data-tr="o">○ できた</button></div>
      </div>
    </div>
    <div id="tEnd" hidden>
      <div class="tsum" id="tSum"></div>
      <p class="note" id="tSumNote"></p>
      <button class="tbig" id="tDone">閉じる</button>
    </div>
  </div>
</div>
<script>
__LOCKJS__
(async function () {
  await unlockTree();
  // 文字の設定（この端末に保存）
  var setting = document.getElementById("setting");
  document.getElementById("setBtn").onclick = function () { setting.hidden = false; };
  document.getElementById("syncNow").onclick = function () { sync(); };
  document.getElementById("setClose").onclick = function () { setting.hidden = true; };
  setting.addEventListener("click", function (e) { if (e.target === setting) setting.hidden = true; });
  document.querySelectorAll("#setting .sec[data-attr]").forEach(function (row) {
    var bs = row.querySelectorAll("button");
    function mark() { bs.forEach(function (b) { b.classList.toggle("on", b.dataset.f === document.documentElement.dataset[row.dataset.attr]); }); }
    bs.forEach(function (b) {
      b.onclick = function () {
        document.documentElement.dataset[row.dataset.attr] = b.dataset.f;
        try { localStorage.setItem(row.dataset.k, b.dataset.f); } catch (e) {}
        mark();
        if (row.dataset.attr === "cap") { paint(); applyFilter(); }   // 1日の上限が変わったら、今日の復習を選び直す
      };
    });
    mark();
  });
  // 答え・編・章はヌルッと開閉する（端末の「視差効果を減らす」がオンなら、すぐ開閉する）
  var reduceMotion = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  function toggle(d) {
    var a = d.querySelector(":scope > .ans, :scope > .in");
    var j = d.querySelector(":scope > summary > .hj");   // ヒントの下の判定ボタン（答えが開いている間は隠す）
    if (reduceMotion || !a.animate) { d.open = !d.open; if (j) { j._ans = d.open; hintJudge(j, 0); } return; }
    if (d._anim) { d._anim.cancel(); d._done(); }   // 動いている途中なら、その場で終わらせる
    var cs = getComputedStyle(a);
    var shut = { height: "0px", paddingTop: "0px", paddingBottom: "0px", opacity: 0 };
    var opening = !d.open;
    if (opening) d.open = true;
    var h = a.offsetHeight;
    var full = { height: h + "px", paddingTop: cs.paddingTop, paddingBottom: cs.paddingBottom, opacity: 1 };
    var ms = Math.min(750, 460 + h / 5);         // 中身が多いほど少しゆっくり
    var dur = opening ? ms : ms * 0.7;
    a.style.overflow = "hidden";
    d._anim = a.animate(opening ? [shut, full] : [full, shut], { duration: dur, easing: "cubic-bezier(.25, .8, .25, 1)" });
    d._done = function () {
      d._anim = null;
      a.style.overflow = "";
      if (!opening) d.open = false;
    };
    d._anim.onfinish = function () { if (d._anim) d._done(); };
    if (j) { j._ans = opening; hintJudge(j, dur); }   // 答えと同じ時間で、入れ替わるように動かす
  }
  document.querySelectorAll("details.q > summary, details.h > summary").forEach(function (sm) {
    sm.addEventListener("click", function (e) { e.preventDefault(); toggle(sm.parentNode); });
  });
__SLIDEJS__
  // ヒント（穴埋め）：「ヒント」でヌルッと開閉する（答えは開かない）。開いたヒントの文をタップすると、ふつうどおり答えが開く
  function slideHint(b) {
    var box = b.parentNode.nextElementSibling, opening = !b.classList.contains("on");
    b.classList.toggle("on", opening);
    b.setAttribute("aria-expanded", String(opening));
    if (!opening) { setFirst(b.parentNode, box, false); hideBlanks(box); }   // 閉じたら1文字目も空欄の答えも消す（次は出ていない状態から）
    var dur = slide(box, opening), j = box.nextElementSibling;
    if (j && j.classList.contains("hj")) hintJudge(j, dur);   // ヒントの下の判定ボタンも、ヒントといっしょに開閉する
  }
  // ヒントの下の判定ボタン（.hj）：ヒントが開いていて、答えが閉じているときだけ出す（ヒントで思い出せたら、答えを開かずに印を付けられる。
  // 答えを開いたら、答えの下のボタンを使う）。j._ans＝答えが開いているか（動いている途中は、動いた先）、j._on＝いま出しているか
  function hintJudge(j, dur) {
    var show = j.previousElementSibling.previousElementSibling.querySelector(".hbtn").classList.contains("on") && !j._ans;
    if (!!j._on === show) return;
    j._on = show;
    slide(j, show, dur);
  }
  // 一覧では、答えの下の判定ボタンを写して、ヒントのすぐ下に置く（ヒントのある問題だけ。最初は隠しておく）。
  // 問題（summary）の中なので、ボタンのすき間を押しても答えが開かないようにする
  document.querySelectorAll("#tree details.q > summary > .hint").forEach(function (h) {
    var j = h.parentNode.parentNode.querySelector(":scope > .ans .judge").cloneNode(true);
    j.classList.add("hj"); j.hidden = true;
    j.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); });
    h.parentNode.insertBefore(j, h.nextSibling);
  });
  // 1文字目：ヒントの空欄の左端に、答えの1文字目を出す・消す（最初は出さない）。ヒントが閉じていれば、いっしょに開く
  function setFirst(row, box, on) {
    var fb = row.querySelector(".fbtn");
    if (fb) { fb.classList.toggle("on", on); fb.setAttribute("aria-pressed", String(on)); }
    box.classList.toggle("fc", on);
  }
  function firstChar(fb) {
    var row = fb.parentNode, hb = row.querySelector(".hbtn"), on = !fb.classList.contains("on");
    setFirst(row, row.nextElementSibling, on);
    if (on && !hb.classList.contains("on")) slideHint(hb);
  }
  // ヒントの空欄：タップすると、その空欄の答えを赤字で出す。もう一度タップで隠す（答えは開かない。テストの中でも同じ）。
  // ヒントは答えの summary の中にあるので、summary より先（capture）で受けて、答えが開かないように止める
  function hideBlanks(box) { box.querySelectorAll(".bl.rv").forEach(function (x) { x.classList.remove("rv"); }); }
  document.addEventListener("click", function (e) {
    var bl = e.target.closest ? e.target.closest(".hint .bl.ba") : null;
    if (!bl) return;
    e.preventDefault(); e.stopPropagation();
    bl.classList.toggle("rv");
  }, true);
  document.querySelectorAll("#tree .hbtn").forEach(function (b) {
    b.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); slideHint(b); });
  });
  document.querySelectorAll("#tree .fbtn").forEach(function (b) {
    b.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); firstChar(b); });
  });
  var KEY = "__LS__-web-open";
  function save() {
    var keys = [];
    document.querySelectorAll("#tree details.h[open]").forEach(function (d) { keys.push(d.dataset.key); });
    try { localStorage.setItem(KEY, JSON.stringify(keys)); } catch (e) {}
  }
  try {
    (JSON.parse(localStorage.getItem(KEY)) || []).forEach(function (k) {
      var d = document.querySelector('details[data-key="' + k + '"]');
      if (d) d.open = true;
    });
  } catch (e) {}
  document.querySelectorAll("#tree details.h").forEach(function (d) { d.addEventListener("toggle", save); });
  document.getElementById("openAll").onclick = function () {
    document.querySelectorAll("#tree details.h").forEach(function (d) { d.open = true; });
  };
  document.getElementById("closeAll").onclick = function () {
    document.querySelectorAll("#tree details.h").forEach(function (d) { d.open = false; });
  };
  // ---- チェック□□□の記録と同期 ----
  // marks = { 問題ID: { v: ["x","o",""], d: ["2026-11-25","2026-11-26",""], t: 変更した時刻(ms) } }
  //   v＝□の印（左から順に、その回の結果）、d＝その印を付けた日
  // ・消さない：□を全部空に戻しても {v:["","",""], t} として残す。見出しが無くなった問題の記録も残す
  // ・合わせ方：問題ごとに t の新しい方を採る（空の端末・古い端末と同期しても、新しい記録は消えない）
  // ・クラウド（DayFlow と同じ Supabase の表）に、本体と日付ごとのバックアップを置く。操作は不要（自動で同期）
  var CLOUD = "__CLOUD__";   // 全端末で共通の保存先
  var MKEY = "__LS__-toc-marks", BKEY = "__LS__-backup-day";
__SRJS__
  function cutoff(per) {          // 期間（d14＝14日、m1＝1ヶ月）前の日
    return per.charAt(0) === "d" ? addDays(today(), -(+per.slice(1))) : monthsAgo(+per.slice(1));
  }
  function monthsAgo(n) {         // nヶ月前の日（3/31 の1ヶ月前は 2/28 のように月末に揃える）
    var t = new Date(), d = new Date(t.getFullYear(), t.getMonth() - n, 1);
    d.setDate(Math.min(t.getDate(), new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate()));
    return dayOf(d);
  }
  function lsGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function lsSet(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  var marks = {};
  try { marks = merge(JSON.parse(lsGet(MKEY)) || {}, {}); } catch (e) {}
  function saveLocal() { lsSet(MKEY, JSON.stringify(marks)); }
  if (navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(function () {});

  var cks = document.querySelectorAll(".ck");
  function paintOne(ck) {
    var id = ck.dataset.id, m = marks[id], v = m ? m.v.slice() : [];
    while (v.length && !v[v.length - 1]) v.pop();     // 後ろの空は数えない
    var L = ladder(m, id);
    var nb = Math.max(3, v.length + (v.length >= 3 && L.stage >= 1 && L.stage <= 3 ? 1 : 0));
    while (ck.children.length < nb) ck.appendChild(document.createElement("i"));
    while (ck.children.length > nb) ck.removeChild(ck.lastChild);
    var hasd = false;
    Array.prototype.forEach.call(ck.children, function (b, i) {
      b.className = (m && m.v[i]) || "";
      var dd = (b.className === "o" || b.className === "x") && m.d[i];
      if (dd) { var q = dd.split("-"); b.dataset.d = (+q[1]) + "/" + (+q[2]); hasd = true; }
      else delete b.dataset.d;
    });
    ck.classList.toggle("hasd", hasd);
    ck.closest("details.q").querySelectorAll(".jundo").forEach(function (u) { u.hidden = !v.length; });   // 答えの下とヒントの下
    var lad = ck.parentNode.querySelector(".lad");
    if (!L.n) { lad.textContent = ""; lad.className = "lad"; }
    else if (L.due === null) { lad.textContent = "◎ 復習不要"; lad.className = "lad s4"; }
    else if (L.due <= today()) {
      if (TD.pick[id]) { lad.textContent = SR_MARK[L.stage] + " 今日の復習"; lad.className = "lad s" + L.stage + " due"; }
      else { lad.textContent = SR_MARK[L.stage] + " 復習待ち"; lad.className = "lad s" + L.stage; }   // 1日の上限を超えた分
    }
    else {
      var p = L.due.split("-");
      lad.textContent = SR_MARK[L.stage] + " " + (+p[1]) + "/" + (+p[2]) + (L.exam ? " 試験前に復習" : " に復習");
      lad.className = "lad s" + L.stage;
    }
  }
  // 進み具合（表紙）：選んでいる回の問題の、復習ラダーの段階ごとの数・今日の復習・今日解いた数。
  // 編・章の見出しにも、その中の◎の数（編は◎の割合の金の線も）を出す
  var RING = 2 * Math.PI * 27;
  function paintProgress() {
    var n = [0, 0, 0, 0, 0], due = 0, wait = 0, solved = 0, t = today(), scope = fl || "";
    document.querySelectorAll("#tree details.q").forEach(function (q) {
      var id = q.querySelector(".ck").dataset.id, m = marks[id], L = ladder(m, id);
      q._st = L.stage;
      if (scope && q.dataset.l !== scope) return;
      n[L.stage]++;
      if (L.due !== null && L.due <= t) { if (TD.pick[id]) due++; else wait++; }
      if (solvedOn(m, t)) solved++;
    });
    var all = n[0] + n[1] + n[2] + n[3] + n[4], r = all ? n[4] / all : 0;
    document.getElementById("pgScope").textContent = scope || "全回";
    document.getElementById("pgDone").textContent = n[4];
    document.getElementById("pgAll").textContent = all;
    document.getElementById("pgPct").textContent = Math.round(r * 100);
    var ring = document.getElementById("pgRing");
    ring.style.strokeDashoffset = RING * (1 - r);
    ring.style.opacity = r ? 1 : 0;             // 0% のときに丸い端だけが点で残らないように
    [4, 3, 2, 1].forEach(function (k) {
      document.querySelector(".seg .s" + k).style.width = (all ? n[k] / all * 100 : 0) + "%";
    });
    var lg = document.querySelectorAll("#pgLg b");
    [4, 3, 2, 1, 0].forEach(function (k, i) { lg[i].textContent = n[k]; });
    var tb = document.getElementById("pgToday");
    tb.classList.toggle("has", due > 0);
    tb.classList.toggle("done", !due && solved > 0);
    tb.setAttribute("aria-pressed", String(fm === "today" || fm === "todo"));
    tb.disabled = !due && !TD.doneN && fm !== "today" && fm !== "todo";   // 復習がない日（今日復習した問題もない日）は押しても空の一覧になるだけなので押せなくする
    document.getElementById("pgDue").innerHTML = due ? "<b>" + due + "</b>問 ›" : (solved ? "完了 ✓" : "なし");
    document.getElementById("pgWait").textContent = wait ? "ほか " + wait + "問は明日以降" : "";
    document.getElementById("pgSolved").textContent = solved;
    document.querySelectorAll("#tree details.h").forEach(function (h) {
      // 問題数・◎の数は選んでいる回の問題だけで数える（全回なら全部）
      var qs = Array.prototype.filter.call(h.querySelectorAll("details.q"), function (q) { return !fl || q.dataset.l === fl; }), k = 0;
      qs.forEach(function (q) { if (q._st === 4) k++; });
      h.querySelector(":scope > summary .hm").textContent = k ? "◎" + k + " / " : "";
      h.querySelector(":scope > summary .hn").textContent = qs.length;
      var bar = h.querySelector(":scope > summary .hbar");
      if (bar) bar.style.width = (qs.length ? k / qs.length * 100 : 0) + "%";
    });
  }
  // 今日の復習に出す問題（1日の上限があれば、忘れていそうな順に上限まで。科目全体で選ぶ）
  var QIDS = Array.prototype.map.call(cks, function (ck) { return ck.dataset.id; });
  var TD = { pick: {}, done: {}, due: 0, wait: 0, solved: 0, doneN: 0 };
  function capNow() { return +document.documentElement.dataset.cap || 0; }
  function paint() {
    TD = pickToday(QIDS.map(function (id) { return { id: id, m: marks[id] }; }), capNow());
    cks.forEach(paintOne); paintProgress();
  }
  paint();
  // 印を付けたときの小さな動き（cls のアニメーションを1回だけ。「視差効果を減らす」がオンなら動かさない）
  function flash(el, cls) {
    if (!el || reduceMotion) return;
    el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls);
    el.addEventListener("animationend", function end(e) {
      if (e.target !== el) return;
      el.classList.remove(cls); el.removeEventListener("animationend", end);
    });
  }
  var timer = null;
  // 印を付ける：答えの下（ヒントを開いたときはヒントの下にも）の「× できなかった」（左）「○ できた」（右）で、次の空いている□に入れる。
  // 「最後の印を消す」で一番右の印を消す。□そのものはタップしても変わらない（タップミス対策）
  function judge(q, r) {
    var ck = q.querySelector(".ck"), id = ck.dataset.id;
    var before = ladder(marks[id], id).stage;
    var m = marks[id] || { v: [], d: [] };
    var v = m.v.slice(), d = m.d.slice();
    while (v.length && !v[v.length - 1]) { v.pop(); d.pop(); }   // 後ろの空は詰める
    if (r) { v.push(r); d.push(today()); }
    else if (v.length) { v.pop(); d.pop(); }
    else return;
    marks[id] = { v: v, d: d, t: Date.now() };
    saveLocal(); paint();
    if (r) {
      flash(ck.children[v.length - 1], "pop");      // 入った印がポンと出る
      if (before !== 4 && ladder(marks[id], id).stage === 4) {   // ◎（復習不要）になったら、問題のまわりが金色に光る
        flash(ck.parentNode.querySelector(".lad"), "pop");
        flash(q, "glow");
      }
    }
    clearTimeout(timer); timer = setTimeout(sync, 1500);
  }
  // ○×を付けたら、画面を動かして次の問題を画面の上から3割ほど（真ん中より少し上）に持ってくる。
  // 次の問題＝いま画面に出ている問題のうち、すぐ後のもの（閉じている編・章・節の中と、絞り込みで隠れた問題は飛ばす）
  function nextQ(q) {
    var all = document.querySelectorAll("#tree details.q"), i = Array.prototype.indexOf.call(all, q);
    for (var k = i + 1; k < all.length; k++) if (all[k].getClientRects().length) return all[k];
    return null;
  }
  function goNext(q) {
    var n = nextQ(q);
    if (!n) return;
    var top = window.scrollY + n.getBoundingClientRect().top - window.innerHeight * 0.3;
    if (Math.abs(top - window.scrollY) < 8) return;
    window.scrollTo({ top: Math.max(0, top), behavior: reduceMotion ? "auto" : "smooth" });
  }
  document.querySelectorAll("details.q .judge button").forEach(function (b) {
    b.addEventListener("click", function (e) {
      e.preventDefault(); e.stopPropagation();     // ヒントの下のボタンは問題（summary）の中なので、答えが開かないように止める
      var q = b.closest("details.q");
      judge(q, b.dataset.r);                       // 判定しても答え・ヒントは開いたまま
      if (b.dataset.r) setTimeout(function () { goNext(q); }, 250);   // 印が入ったのを見てから動かす（「最後の印を消す」では動かない）
    });
  });

  var stEl = document.getElementById("syncStatus");
  // 同期の状態：設定画面に詳しく出す。失敗したときだけ、問題の一覧の上にも出す
  var lastOk = 0, lastErr = "";
  function status(kind, err) {          // kind: "busy" | "ok" | "bad"
    if (kind === "ok") { lastOk = Date.now(); lastErr = ""; }
    if (kind === "bad") lastErr = err;
    var st = document.getElementById("syncSt"), sub = document.getElementById("syncSub");
    var n = Object.keys(marks).filter(function (k) { return marks[k].v.join(""); }).length;
    var when = lastOk ? "最後に同期した時刻：" + new Date(lastOk).toLocaleString("ja-JP", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" }) : "まだ同期していません";
    if (kind === "busy") { st.textContent = "同期中…"; st.className = "st wait"; }
    else if (lastErr) { st.textContent = "× 同期できていません"; st.className = "st bad"; }
    else { st.textContent = "✓ 同期できています"; st.className = "st"; }
    sub.textContent = when + "／印のある問題：" + n + "問" + (lastErr ? "／理由：" + lastErr + "（記録はこの端末に残っています。1分後に自動でやり直します）" : "");
    stEl.hidden = !lastErr;
    stEl.textContent = lastErr ? "同期できていません（記録はこの端末に残っています）。右上の設定で確認できます" : "";
  }
  async function cloudPut(key, data) {
    var res = await fetch(SUPA_URL + "/rest/v1/dayflow_data", {
      method: "POST",
      headers: Object.assign({ "Content-Type": "application/json", Prefer: "resolution=merge-duplicates" }, H),
      body: JSON.stringify({ user_email: key, data: data, updated_at: new Date().toISOString() })
    });
    if (!res.ok) throw "送信 HTTP " + res.status;
  }
  var busy = false, again = false, retry = null;
  async function sync() {
    if (busy) { again = true; return; }
    busy = true; clearTimeout(retry);
    status("busy");
    try {
      var cloud = await cloudGet(CLOUD);
      var remote = (cloud && cloud.marks) || {};
      var merged = merge(marks, remote);
      marks = merged; saveLocal(); paint();
      var changed = JSON.stringify(merged) !== JSON.stringify(merge(remote, {}));
      if (changed) await cloudPut(CLOUD, { marks: merged });
      var day = today();
      if (changed || lsGet(BKEY) !== day) {         // 日付ごとのバックアップ（その日の最新）
        await cloudPut("__BACKUP__:" + day, { marks: merged });
        lsSet(BKEY, day);
      }
      status("ok");
    } catch (e) {
      status("bad", String(e));
      retry = setTimeout(sync, 60000);
    } finally {
      busy = false;
      if (again) { again = false; sync(); }
    }
  }
  document.addEventListener("visibilitychange", function () { if (!document.hidden) sync(); });
  window.addEventListener("pageshow", function (e) { if (e.persisted) sync(); });

  sync();
  // 絞り込み：印（すべて／今日の復習／×の数）と回。該当する問題を含む見出しは開く（問題そのものは開かない）
  var FKEY = "__LS__-web-filter", fm = "all", fl = "", per = document.getElementById("oldPer");
  var fMode = document.getElementById("fMode"), fLes = document.getElementById("fLes");
  function hit(q) {
    if (fl && q.dataset.l !== fl) return false;
    if (fm === "all") return true;
    var m = marks[q.querySelector(".ck").dataset.id];
    if (fm === "todo") return !!TD.pick[q.querySelector(".ck").dataset.id];   // 今日の復習のうち、まだ復習していない問題
    if (fm === "today") { var tid = q.querySelector(".ck").dataset.id; return !!(TD.pick[tid] || TD.done[tid]); }   // 今日復習した問題も残す
    if (fm === "old") { var ld = lastDay(m); return ld !== "" && ld <= cutoff(per.value); }
    var nx = m ? m.v.filter(function (c) { return c === "x"; }).length : 0;
    return nx >= +fm.slice(1);
  }
  var cnt = 0;
  function walk(el, on) {          // el の中に表示する問題があれば true
    var any = false;
    el.querySelectorAll(":scope > details, :scope > .in > details").forEach(function (c) {
      var show = c.classList.contains("q") ? hit(c) : walk(c, on);
      if (show && c.classList.contains("q")) cnt++;
      c.classList.toggle("hide", !show);
      if (on && show && !c.classList.contains("q")) c.open = true;
      any = any || show;
    });
    return any;
  }
  function applyFilter() {
    cnt = 0;
    var on = fm !== "all" || fl !== "";
    var any = walk(document.getElementById("tree"), on);
    fMode.value = fm; fLes.value = fl;
    fMode.parentNode.classList.toggle("on", fm !== "all");
    fLes.parentNode.classList.toggle("on", fl !== "");
    document.getElementById("perWrap").hidden = fm !== "old";
    document.getElementById("cnt").textContent = on ? cnt + "問" : "";
    document.getElementById("none").hidden = any;
    paintProgress();                 // 進み具合は選んでいる回について出す
    try { localStorage.setItem(FKEY, JSON.stringify({ m: fm, l: fl, p: per.value })); } catch (e) {}
  }
  fMode.onchange = function () { fm = fMode.value; applyFilter(); };
  fLes.onchange = function () { fl = fLes.value; applyFilter(); };
  per.onchange = function () { applyFilter(); };
  // 表紙の「今日の復習」：絞り込みを「今日の復習」にして一覧へ（もう一度押すと「すべて」に戻す）
  document.getElementById("pgToday").onclick = function () {
    fm = fm === "today" || fm === "todo" ? "all" : "today";
    applyFilter();
    if (fm === "today") document.getElementById("tools").scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
  };
  try {
    var f0 = JSON.parse(localStorage.getItem(FKEY)) || {};
    if (fMode.querySelector('option[value="' + f0.m + '"]')) fm = f0.m;
    if (f0.l === "" || fLes.querySelector('option[value="' + f0.l + '"]')) fl = f0.l || "";
    if (per.querySelector('option[value="' + f0.p + '"]')) per.value = f0.p;
  } catch (e) {}
  // 入口ページのカードから開いたとき（#les=回の名前）：回のカード→その回だけ（絞り込みは「すべて」）、
  // web確認問題のカード（#les= が空）→全回（絞り込みは前のまま）。# は読んだら消す（開き直しで絞り込みが戻らないように）
  // 入口ページの「今日の復習」（#les=&f=today）→全回の今日の復習
  var hl = location.hash.match(/^#les=([^&]*)(?:&f=(\\w+))?$/);
  if (hl) {
    var want = null;
    try { want = decodeURIComponent(hl[1]); } catch (e) {}
    if (want === "") fl = "";
    else if (want !== null && Array.prototype.some.call(fLes.options, function (o) { return o.value === want; })) { fl = want; fm = "all"; }
    if (hl[2] === "today") fm = "today";
    try { history.replaceState(null, "", location.pathname + location.search); } catch (e) {}
  }
  if (!QIDS.length) document.getElementById("none").textContent = "まだ問題がありません";
  applyFilter();
  // ---- テスト：いまの絞り込み・回の問題を、ばらばらの順で1問ずつ ----
  // ×はいつでも記録する（✖に戻って明日の復習へ）。○は今日の復習の問題（復習日が来た問題）と未着手の問題だけ記録し、
  // まだ復習日が来ていない問題の○は記録しない（早く解けただけで間隔が伸びないように。予定どおり出る）
  var tEl = document.getElementById("test"), tPool = [], tQs = [], tI = 0, tRes = [];
  function tView(v) {
    document.getElementById("tStart").hidden = v !== "start";
    document.getElementById("tCard").hidden = v !== "card";
    document.getElementById("tEnd").hidden = v !== "end";
    document.getElementById("tProg").textContent = v === "card" ? (tI + 1) + " / " + tQs.length : "";
    tEl.scrollTop = 0;
  }
  function tOpen(on) {
    tEl.hidden = !on;
    document.documentElement.style.overflow = on ? "hidden" : "";   // 後ろの一覧が動かないように
    if (!on) applyFilter();             // 終わったら一覧を出し直す（今日の復習で済んだ問題を外す）
  }
  document.getElementById("testBtn").onclick = function () {
    tPool = Array.prototype.filter.call(document.querySelectorAll("#tree details.q"), hit);
    document.getElementById("tPool").textContent = tPool.length;
    document.querySelectorAll("#tStart [data-n]").forEach(function (b) { b.disabled = !tPool.length; });
    tView("start"); tOpen(true);
  };
  document.querySelectorAll("#tStart [data-n]").forEach(function (b) {
    b.onclick = function () {
      var a = tPool.slice();
      for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)), t = a[i]; a[i] = a[j]; a[j] = t; }   // ばらばらに（Fisher–Yates）
      tQs = +b.dataset.n ? a.slice(0, +b.dataset.n) : a; tI = 0; tRes = [];
      if (tQs.length) tShowQ();
    };
  });
  function tShowQ() {
    var q = tQs[tI], pg = q.querySelector(".pg");
    document.getElementById("tNo").textContent = q.querySelector(".no").textContent;
    document.getElementById("tPg").textContent = pg ? pg.textContent : "";
    document.getElementById("tAdv").hidden = !q.querySelector(".adv");
    document.getElementById("tLes").textContent = q.dataset.l;
    document.getElementById("tQ").innerHTML = q.querySelector(".qt").innerHTML;   // 問題文の改行も残す
    document.getElementById("tA").innerHTML = q.querySelector(".atext").innerHTML;
    var hn = q.querySelector(".hint"), hb = document.getElementById("tHintBtn"), hx = document.getElementById("tHint");
    if (hx._anim) { hx._anim.cancel(); hx._anim = null; hx.style.overflow = ""; }
    document.getElementById("tHRow").hidden = !hn;
    hb.classList.remove("on"); hb.setAttribute("aria-expanded", "false");   // ヒントは閉じた状態から
    hx.hidden = true; hx.innerHTML = hn ? hn.innerHTML : "";
    document.getElementById("tFcBtn").hidden = !(hn && hn.querySelector(".bl.ba"));
    setFirst(hb.parentNode, hx, false);                                       // 1文字目も出ていない状態から
    hideBlanks(hx);                                                           // 空欄の答えも隠した状態から
    var hj = document.getElementById("tHJ");
    hj._on = false; hj._ans = false; slide(hj, false, 0);                     // ヒントの下の判定ボタンも隠した状態から
    document.getElementById("tAns").hidden = true;
    document.getElementById("tShow").hidden = false;
    tView("card");
  }
  document.getElementById("tHintBtn").onclick = function () { slideHint(this); };
  document.getElementById("tFcBtn").onclick = function () { firstChar(this); };
  document.getElementById("tShow").onclick = function () {
    document.getElementById("tAns").hidden = false;
    this.hidden = true;
    var hj = document.getElementById("tHJ");
    hj._ans = true; hintJudge(hj, 0);           // 答えを見たら、答えの下のボタンだけにする
  };
  document.querySelectorAll("#tCard [data-tr]").forEach(function (b) {   // 答えの下とヒントの下
    b.onclick = function () {
      var q = tQs[tI], id = q.querySelector(".ck").dataset.id, r = b.dataset.tr, L = ladder(marks[id], id);
      var rec = r === "x" || !L.n || (L.due !== null && L.due <= today());
      if (rec) judge(q, r);
      tRes.push({ r: r, rec: rec });
      if (++tI < tQs.length) tShowQ(); else tEnd();
    };
  });
  function tEnd() {
    var o = 0, x = 0, skip = 0;
    tRes.forEach(function (t) { if (t.r === "x") x++; else { o++; if (!t.rec) skip++; } });
    document.getElementById("tSum").innerHTML = '<span class="o">○<b>' + o + '</b></span><span class="x">×<b>' + x + '</b></span>';
    document.getElementById("tSumNote").textContent = (x ? "× の " + x + "問は、明日の復習に入りました。" : "全部できました。") +
      (skip ? "○ のうち " + skip + "問は、まだ復習日が来ていないので記録していません（予定どおり出ます）。" : "");
    tView("end");
  }
  document.getElementById("tClose").onclick = function () { tOpen(false); };
  document.getElementById("tDone").onclick = function () { tOpen(false); };
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !tEl.hidden) tOpen(false); });
  // 試験日の案内（設定画面）。試験は build.py の EXAMS
  (function () {
    var el = document.getElementById("examNote"), w = (EXAM_FROM / 7) + "〜" + (EXAM_TO / 7) + "週間前", W = "日月火水木金土";
    function wd(s) { var p = s.split("-"); return W.charAt(new Date(+p[0], +p[1] - 1, +p[2]).getDay()); }
    function md(s) { var p = s.split("-"); return (+p[1]) + "/" + (+p[2]); }
    function when(e) {               // 2027年5月23日（日）／2027年8月20日（金）〜22日（日）
      var a = e.d.split("-"), b = (e.e || e.d).split("-");
      var s = a[0] + "年" + (+a[1]) + "月" + (+a[2]) + "日（" + wd(e.d) + "）";
      if (e.e && e.e !== e.d) s += "〜" + (b[1] === a[1] ? "" : (+b[1]) + "月") + (+b[2]) + "日（" + wd(e.e) + "）";
      return s;
    }
    if (!EXAMS.length) { el.textContent = "まだ決まっていません。決まると、試験日の" + w + "に、しばらく出ていない問題（◎も）をまとめて復習に出します。"; return; }
    var ex = nextExam();
    el.textContent = EXAMS.map(function (e) { return e.name + " " + when(e); }).join("・") + "。" + (ex
      ? "次の" + ex.name + "の" + w + "（" + md(addDays(ex.d, -EXAM_FROM)) + "〜" + md(addDays(ex.d, -EXAM_TO)) +
        "）に、しばらく出ていない問題（◎も）をまとめて復習に出します。直前の" + (EXAM_TO / 7) + "週間はテキストを回すために空けておきます。"
      : "予定の試験はすべて終わりました。");
  })();
  document.querySelectorAll("a[data-fresh]").forEach(function (a) {
    a.addEventListener("click", function (e) {
      e.preventDefault();
      location.href = a.getAttribute("href") + "?v=" + Date.now();
    });
  });
})();
</script>
</body>
</html>
"""


def build_web(sub, lessons, tree, lock="", n=0):
    """問題集のページを作る。tree＝問題の木の HTML（鍵付きは空にして、lock に合言葉の欄と暗号を入れる）"""
    les = "\n".join(f'      <option value="{html.escape(l)}">{html.escape(l)}</option>' for l in lessons)
    page = (WEB_HTML.replace("__FONTS__", FONTS).replace("__BASE__", BASE_CSS)
            .replace("__NAME__", sub["name"]).replace("__EN__", sub["en"]).replace("__LS__", sub["ls"])
            .replace("__SETEN__", sub.get("set_en", "Web Review")).replace("__SETH__", set_html(sub)).replace("__SET__", set_name(sub))
            .replace("__CLOUD__", sub["cloud"]).replace("__BACKUP__", sub["backup"])
            .replace("__BACKCSS__", BACK_CSS).replace("__SELCSS__", SEL_CSS).replace("__LOCKCSS__", LOCK_CSS)
            .replace("__LOCKJS__", LOCK_JS.replace("__DONE__", 'document.getElementById("tree").innerHTML = html;'))
            .replace("__SLIDEJS__", SLIDE_JS)
            .replace("__TREE__", tree).replace("__LOCK__", lock).replace("__LESSONS__", les).replace("__SRJS__", sr_js()))
    (BASE / sub["page"]).write_text(with_version(page), encoding="utf-8")
    print(f"{sub['name']} {set_name(sub)}: {n}問 → {sub['page']}" + ("（鍵付き）" if sub.get("lock") else ""))


# ---------- 鍵付きの問題集（中身を暗号にしてサイトに載せる。合言葉を入れた端末でだけ読める） ----------
@functools.lru_cache(maxsize=None)
def site_key():
    """合言葉（private のリポジトリの site_key.txt）から、サイトで共通の鍵を作る（ページの unlockTree と同じ作り方）"""
    f = DATA / "site_key.txt"
    if not f.exists():
        raise SystemExit(f"エラー: 合言葉のファイル {f} がありません（private のリポジトリ {DATA.name} を隣に置いてください）")
    pw = re.sub(r"[\s\-\u2010-\u2015\u30fc]", "", unicodedata.normalize("NFKC", f.read_text(encoding="utf-8")).lower())
    if len(pw) < 10:
        raise SystemExit("エラー: 合言葉が短すぎます（10文字以上）")
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), LOCK_SALT.encode(), LOCK_ITER, 32)


def encrypt(text):
    """AES-GCM で暗号にする。初期化ベクトルは中身から決める（中身が同じなら同じ暗号になり、作り直しても版が変わらない）"""
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:
        raise SystemExit("エラー: 暗号に cryptography が必要です（pip install cryptography）")
    key, data = site_key(), text.encode("utf-8")
    iv = hmac.new(hmac.new(key, b"iv", hashlib.sha256).digest(), data, hashlib.sha256).digest()[:12]
    b64 = lambda b: base64.b64encode(b).decode()
    return {"v": 1, "salt": LOCK_SALT, "iter": LOCK_ITER, "iv": b64(iv), "ct": b64(AESGCM(key).encrypt(iv, data, None))}


def decrypt(enc):
    """encrypt の逆（確かめ用）"""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    return AESGCM(site_key()).decrypt(base64.b64decode(enc["iv"]), base64.b64decode(enc["ct"]), None).decode("utf-8")


# 合言葉の欄の見た目と、暗号を開く JS（問題集のページと間違いノートで共通。__DONE__＝開いた中身の使い方）
LOCK_CSS = """  /* 鍵付きの問題集の合言葉 */
  .lock { margin: 26px 10px 10px; padding: 22px 18px 18px; border-radius: 16px; background: var(--card); border: 1px solid var(--line);
    box-shadow: var(--shadow); text-align: center; font-family: var(--sans); }
  .lock[hidden] { display: none; }
  .lk-t { font-size: 18px; font-weight: 700; letter-spacing: .06em; color: var(--ink); }
  .lk-d { margin: 8px 0 14px; font-size: 13px; line-height: 1.7; color: var(--ink2); }
  .lock input { font: inherit; font-size: 18px; letter-spacing: .08em; width: 100%; max-width: 280px; box-sizing: border-box;
    padding: 10px 14px; border-radius: 12px; border: 1px solid var(--line2); background: #fff; color: var(--ink); text-align: center; }
  .lock button { display: block; margin: 12px auto 0; font: inherit; font-size: 15px; font-weight: 700; letter-spacing: .1em;
    min-width: 140px; min-height: 44px; border-radius: 12px; border: 0; background: var(--navy); color: var(--cream); cursor: pointer; }
  .lk-m { margin: 10px 0 0; min-height: 1.4em; font-size: 13px; color: var(--red); }"""

LOCK_JS = """  // 鍵付きの問題集：暗号にした中身（#enc）を、この端末に覚えた鍵か、合言葉から作った鍵で開いて #tree に入れる。
  // 鍵はこのサイトで共通（合言葉は private のリポジトリの site_key.txt）。端末ごとに最初の1回だけ合言葉を入れる
  async function unlockTree() {
    var enc = document.getElementById("enc");
    if (!enc) return;
    var p = JSON.parse(enc.textContent), box = document.getElementById("lock"), KK = "kigyoho-site-key";
    function bytes(t) { var b = atob(t), u = new Uint8Array(b.length); for (var i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; }
    function b64(u) { var t = ""; for (var i = 0; i < u.length; i++) t += String.fromCharCode(u[i]); return btoa(t); }
    async function open(raw) {
      try {
        var key = await crypto.subtle.importKey("raw", raw, "AES-GCM", false, ["decrypt"]);
        return new TextDecoder().decode(await crypto.subtle.decrypt({ name: "AES-GCM", iv: bytes(p.iv) }, key, bytes(p.ct)));
      } catch (e) { return null; }
    }
    var saved = null;
    try { saved = localStorage.getItem(KK); } catch (e) {}
    var html = saved ? await open(bytes(saved)) : null;
    if (html === null) {
      var form = document.getElementById("lockForm"), inp = document.getElementById("lockPass"), msg = document.getElementById("lockMsg");
      box.hidden = false;
      html = await new Promise(function (done) {
        form.addEventListener("submit", async function (e) {
          e.preventDefault();
          // 大文字・全角・空白・ハイフンの違いは気にしない（build.py の site_key と同じ）
          var pass = inp.value.normalize("NFKC").toLowerCase().replace(/[\\s\\-\\u2010-\\u2015\\u30fc]/g, "");
          if (!pass) return;
          msg.textContent = "確かめています…";
          try {
            var base = await crypto.subtle.importKey("raw", new TextEncoder().encode(pass), "PBKDF2", false, ["deriveBits"]);
            var raw = new Uint8Array(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256",
              salt: new TextEncoder().encode(p.salt), iterations: p.iter }, base, 256));
            var t = await open(raw);
            if (t === null) { msg.textContent = "合言葉が違います"; return; }
            try { localStorage.setItem(KK, b64(raw)); } catch (e2) {}
            done(t);
          } catch (e3) { msg.textContent = "この端末では開けませんでした（" + e3 + "）"; }
        });
        inp.focus();
      });
      box.hidden = true;
    }
    __DONE__
  }"""


LOCK_HTML = """  <div id="lock" class="lock" hidden><form id="lockForm" autocomplete="off">
    <div class="lk-t">合言葉を入れてください</div>
    <p class="lk-d">この問題集は、合言葉を入れた端末でだけ読めます。<br>この端末で一度入れると、次からは入れなくても開きます。</p>
    <input id="lockPass" type="text" autocapitalize="off" autocomplete="off" autocorrect="off" spellcheck="false" aria-label="合言葉">
    <button type="submit">開く</button>
    <p id="lockMsg" class="lk-m" aria-live="polite"></p>
  </form></div>
  <script type="application/json" id="enc">__ENC__</script>"""


def build_locked(sub):
    """鍵付きの問題集：元データ（DATA）があれば暗号にして作り直す。なければ前に作った暗号（lock/）をそのまま使う"""
    store = LOCK_DIR / f"{sub['id']}.json"
    if csv_path(sub).exists():
        root, les = load_web(sub)
        qs = web_qs(root)
        nos = [q["no"] for q in qs]
        bad = sorted({x for x in nos if not x or nos.count(x) > 1})
        if bad:
            raise SystemExit(f"エラー: {sub['csv']} の No が空か、重なっています（No は問題集の中で1つずつ）: {bad}")
        ids = [qid(sub, q) for q in qs]
        bad = sorted({x for x in ids if ids.count(x) > 1})
        if bad:
            raise SystemExit(f"エラー: {sub['csv']} の ID（id 列、なければ No）が重なっています（ID は記録のキーなので、問題集の中で1つずつ）: {bad}")
        if sub.get("role") == "yoten":
            off = next((i for i, x in enumerate(nos) if x != str(i + 1)), None)
            if off is not None:
                print(f"注意: {sub['name']} {set_name(sub)} の No が上から 1, 2, 3, … の順になっていません（{off + 1}問目が No.{nos[off]}）。"
                      "要点問題集の No はページの上から順に振り直す（記録のキーは id 列なので、印は消えない）")
        if any(not q["lesson"] for q in qs):
            raise SystemExit(f"エラー: {sub['csv']} の先頭に lesson 行（例: lesson,,,第1回,）が必要です")
        counts = {l: 0 for l in les}
        for q in qs:
            counts[q["lesson"]] += 1
        meta = {"lessons": [[l, counts[l]] for l in les], "n": len(qs), "ids": [hid(i) for i in web_ids(root, sub)]}
        tree = web_nodes(root, sub)
        enc = encrypt(tree) if qs else None
        if enc and decrypt(enc) != tree:
            raise SystemExit(f"エラー: {sub['id']} の暗号を開き直すと中身が合いません")
        LOCK_DIR.mkdir(exist_ok=True)
        store.write_text(json.dumps({"meta": meta, "enc": enc}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    elif store.exists():
        d = json.loads(store.read_text(encoding="utf-8"))
        meta, enc = d["meta"], d["enc"]
        print(f"注意: {sub['name']} {set_name(sub)} の元データ（{csv_path(sub)}）がないので、前に作った中身のまま出します")
    else:
        meta, enc = {"lessons": [], "n": 0, "ids": []}, None
    lock = LOCK_HTML.replace("__ENC__", json.dumps(enc).replace("</", "<\\/")) if enc else ""
    build_web(sub, [l for l, _ in meta["lessons"]], "", lock, meta["n"])
    (BASE / sub["counts"]).write_text(json.dumps(dict(meta["lessons"]), ensure_ascii=False) + "\n", encoding="utf-8")
    return {"sub": sub, "lessons": [tuple(x) for x in meta["lessons"]], "n": meta["n"], "hs": " ".join(meta["ids"]), "pdfs": {}}


# ---------- 間違いノート（計算問題などで、どう間違えたかと、その防ぎ方） ----------
# web確認問題は知識の確認、間違いノートは計算問題などのミス（ケアレスミスも）を減らすためのもの。PDF・□の記録・復習はない。
# 元データは private のリポジトリ DATA（ユーザーが Claude に送ったものを Claude が書く。書き方は CLAUDE.md の「間違いノート」）
#   miss_rules.csv＝防ぎ方（id, kind＝ミスの種類, rule＝次に同じミスをしないためにすること）
#   misses.csv＝ミス1件ずつ（id, date, subject, source＝問題, topic＝論点, rule＝防ぎ方の id, what＝どう間違えたか, right＝正しくは, why＝原因）
# 同じミスは同じ防ぎ方に付けるので、防ぎ方ごとの件数＝そのミスをした回数になる
# start＝ノートを始めた日（ページを作った日。これより前の日は、ミスがあっても記録がそろっていない）
MISS = {"id": "miss", "name": "間違いノート", "en": "Error Log", "page": "miss.html", "csv": "misses.csv", "rules": "miss_rules.csv",
        "start": "2026-12-28"}
MISS_SUBJECTS = ["財務会計論", "管理会計論", "監査論", "企業法"]  # 絞り込みに出す順（ミスのある科目だけ出す）
# ミスの種類（まとまりごと。それぞれの意味は CLAUDE.md）。1つ目のまとまりの件数を、表紙に「うちケアレスミス」と出す
MISS_GROUPS = [
    ("ケアレスミス", ["読み落とし", "写し間違い", "電卓・計算", "集計もれ", "符号・貸借の逆", "単位・端数", "月数・日数", "答え方"]),
    ("知識・解き方", ["処理の覚え違い", "解き方", "時間配分"]),
]
MISS_COLS = {"rules": ["id", "kind", "rule"], "csv": ["id", "date", "subject", "source", "topic", "rule", "what", "right", "why"]}
# 文の中で使えるタグ（列ごと。ほかの列は字のまま出す）
MISS_TAGS = {"rule": ["b"], **dict.fromkeys(["what", "right", "why"], ["b", "u", "br", "table", "colgroup", "col", "tr", "th", "td"])}


def tag_error(text, allow):
    """タグの書き間違い（閉じ忘れなど）があれば、その説明。1か所崩れると後ろのカードまで崩れるので、ページを作る前に見つける"""
    opened = []
    for m in re.finditer(r"<(?:(/?)([a-z]+)(?:\s[^<>]*|/)?>)?", text):
        close, name = m.groups()
        if name not in allow:  # タグでない「<」（name は None）も
            return f"「{m[0] if name else text[m.start():m.start() + 10]}」は使えません（使えるタグは {' '.join(allow)}。字の「<」は全角の「＜」で書く）"
        if close and (not opened or opened.pop() != name):
            return f"</{name}> の前に、対になる <{name}> がありません"
        if not close and name not in ("br", "col"):
            opened.append(name)
    return f"<{opened[-1]}> が閉じていません" if opened else ""


def load_miss():
    """間違いノートの元データを読んで確かめる。戻り値は (防ぎ方のリスト, ミスのリスト)。元データがなければ None"""
    if not all((DATA / MISS[k]).exists() for k in MISS_COLS):
        return None
    bad, data = [], {}
    for k, cols in MISS_COLS.items():
        name, data[k] = MISS[k], []
        with open(DATA / name, encoding="utf-8", newline="") as f:
            rd = csv.DictReader(f)
            if rd.fieldnames != cols:
                raise SystemExit(f"エラー: {name} の1行目は {','.join(cols)} にしてください（今は {','.join(rd.fieldnames or [])}）")
            for r in rd:
                # 数字の 12,000 などのカンマを " " で囲み忘れると、列がずれる
                if None in r or None in r.values():
                    bad.append(f'{name} の {rd.line_num}行目：列の数が合いません（カンマのある文は " " で囲む）')
                    continue
                data[k].append({c: v.strip() for c, v in r.items()})
        ids = [r["id"] for r in data[k]]
        bad += [f"{name} の id {x or '（空）'}：id は 1, 2, 3, … の番号で、1つずつにする" for x in dict.fromkeys(ids)
                if not re.fullmatch(r"[1-9][0-9]*", x) or ids.count(x) > 1]
        bad += [f"{name} の id {r['id']}：{c} の{e}" for r in data[k] for c in cols if c in MISS_TAGS
                for e in [tag_error(r[c], MISS_TAGS[c])] if e]
    rules, misses = data["rules"], data["csv"]
    kinds = [k for _, ks in MISS_GROUPS for k in ks]
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date()  # 日本の今日
    for r in rules:
        if r["kind"] not in kinds:
            bad.append(f"{MISS['rules']} の id {r['id']}：種類「{r['kind']}」がありません（使えるのは {' / '.join(kinds)}）")
        if not r["rule"]:
            bad.append(f"{MISS['rules']} の id {r['id']}：rule が空です")
    for m in misses:
        at = f"{MISS['csv']} の id {m['id']}"
        try:
            day = datetime.date.fromisoformat(m["date"]) if re.fullmatch(r"\d{4}-\d\d-\d\d", m["date"]) else None
        except ValueError:
            day = None
        if day is None or day > now:
            bad.append(f"{at}：date「{m['date']}」は、今日までの日付を 2026-12-28 の形で")
        if m["subject"] not in MISS_SUBJECTS:
            bad.append(f"{at}：科目「{m['subject']}」がありません（使えるのは {' / '.join(MISS_SUBJECTS)}。増やすときは build.py の MISS_SUBJECTS）")
        if m["rule"] not in {r["id"] for r in rules}:
            bad.append(f"{at}：防ぎ方の id「{m['rule']}」が {MISS['rules']} にありません")
        bad += [f"{at}：{c} が空です" for c in ("source", "what", "right") if not m[c]]
    if bad:
        raise SystemExit(f"エラー: {MISS['name']}の元データを直してください\n  " + "\n  ".join(bad))
    for r in rules:
        if not any(m["rule"] == r["id"] for m in misses):
            print(f"注意: {MISS['name']}の防ぎ方 id {r['id']} は、まだどのミスにも付いていないので、ページに出ません")
    return rules, misses


MISS_HTML = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Cache-Control" content="no-cache">
<meta name="theme-color" content="#1b2644">
<title>__NAME__</title>
__FONTS__
<script>
  // 文字の設定（問題集のページの設定画面で選ぶ。この端末に保存）を、描画の前に反映する
  try {
    document.documentElement.dataset.tf = localStorage.getItem("kigyoho-font-title") || "a";
    document.documentElement.dataset.qf = localStorage.getItem("kigyoho-font-q") || "a";
  } catch (e) { document.documentElement.dataset.tf = document.documentElement.dataset.qf = "a"; }
</script>
<style>
__BASE__
  body { padding-bottom: 56px; }
  [hidden] { display: none !important; }
  /* ---- 表紙：戻る・タイトル・件数 ---- */
  .cover { padding: 12px 0 18px; }
  .cover::after { content: "Σ"; right: -4px; top: -42px; font-size: 210px; }   /* 右上の透かし（問題集は §。ここは計算のミスなので Σ） */
  .top { display: flex; margin-bottom: 10px; }
__BACKCSS__
  h1 { font-size: 29px; font-weight: 700; color: #f8f2e4; margin: 0; letter-spacing: .06em; line-height: 1.3; }
  h1 .eb { display: block; font-size: 15px; margin-bottom: 2px; }
  .sum { margin-top: 16px; display: flex; align-items: center; gap: 18px; padding: 14px 16px; border-radius: 16px;
    background: rgba(255, 255, 255, .055); border: 1px solid rgba(220, 192, 138, .25); color: rgba(246, 239, 223, .82); font-size: 13px; }
  .sum b { font-family: var(--serif-en); font-weight: 600; color: #f8f2e4; line-height: 1; }
  .s30 { flex: 1; min-width: 0; }
  .s30 .sv { font-size: 15px; font-weight: 700; color: #f8f2e4; }
  .s30 b { font-size: 44px; margin-right: 3px; }
  .s30 .sp { display: block; margin-top: 2px; font-size: 12px; }
  .sl3 { margin: 0; padding-left: 18px; border-left: 1px solid rgba(220, 192, 138, .25); display: grid; grid-template-columns: auto auto;
    align-items: baseline; gap: 3px 14px; }
  .sl3 dd { margin: 0; text-align: right; white-space: nowrap; }
  .sl3 b { font-size: 22px; margin-right: 2px; }
  /* ---- 絞り込み・見方 ---- */
  .tools { padding: 16px 0 14px; }
__SELCSS__
  .frow { display: flex; flex-wrap: wrap; gap: 7px; }   /* 幅は選択肢の長さに合わせる（字が切れないように）。iPhone では3つが1行に入る */
  .frow .sel { display: flex; flex: 1 1 auto; }
  .frow .sel select { flex: 1 1 auto; font-size: 14px; padding: 8px 22px 8px 12px; }
  .frow .sel::after { right: 10px; }
  .vw { display: grid; grid-template-columns: 1fr 1fr; gap: 4px; margin-top: 12px; padding: 4px; border-radius: 999px;
    background: #ece5d6; }
  .vw button { font: inherit; font-size: 15px; font-weight: 700; letter-spacing: .04em; min-height: 38px; border: 0; border-radius: 999px;
    background: none; color: var(--ink2); cursor: pointer; }
  .vw button[aria-pressed=true] { background: var(--navy); color: var(--cream); }
  /* ---- 防ぎ方：種類ごとのカード（見出しの下の金の線＝件数の棒。いちばん多い種類がいっぱいの長さ）に、防ぎ方を1行ずつ ---- */
  .kc, .ms1 { background: var(--card); border: 1px solid var(--line); border-radius: 16px; margin-bottom: 14px; overflow: hidden;
    box-shadow: var(--shadow); }
  .kh { position: relative; display: flex; align-items: baseline; gap: 10px; margin: 0; padding: 12px 16px 10px; font-size: 16px;
    font-weight: 700; letter-spacing: .04em; color: var(--gold-d); border-bottom: 1px solid var(--line); }
  .kh .kn { margin-left: auto; font-size: 12.5px; font-weight: 400; letter-spacing: 0; color: var(--mute); font-family: var(--sans); }
  .kh .kn b { font-family: var(--serif-en); font-size: 19px; font-weight: 600; color: var(--ink); margin-right: 1px; }
  .kh i { position: absolute; left: 0; bottom: -1px; height: 3px; border-radius: 0 2px 2px 0; background: linear-gradient(90deg, #e3c88f, #b8904f); }
  .rule + .rule { border-top: 1px solid var(--line); }
  .rb { display: grid; grid-template-columns: 1fr auto; align-items: center; gap: 4px 14px; width: 100%; box-sizing: border-box;
    padding: 12px 16px 11px; border: 0; background: none; color: var(--ink); font: inherit; text-align: left; cursor: pointer; }
  .rt { font-size: 16px; line-height: 1.75; letter-spacing: .02em; }
  .rn { white-space: nowrap; font-size: 13px; font-family: var(--sans); color: var(--ink2); }
  .rn b { font-family: var(--serif-en); font-size: 28px; font-weight: 600; line-height: 1; color: var(--ink); margin-right: 1px; }
  .rn.many b { color: var(--red); }
  .ri { grid-column: 1 / -1; display: flex; align-items: center; gap: 0 10px; font-size: 12px; font-family: var(--sans); color: var(--mute); }
  .ri span:not(:last-child) { flex: none; }     /* 「最後 12/22（6日前）」の途中で折り返さない */
  .ri::after { content: ""; flex: none; width: 7px; height: 7px; margin: 0 4px 3px auto; border-right: 1.5px solid var(--gold);
    border-bottom: 1.5px solid var(--gold); transform: rotate(45deg); transition: transform .25s; }
  .rb[aria-expanded=true] .ri::after { transform: translateY(3px) rotate(-135deg); }
  .rl { border-top: 1px solid var(--line); background: var(--tint); }
  /* ---- ミス1件：× どう間違えたか・○ 正しくは・原因 ---- */
  .ms { padding: 13px 16px 14px; }
  .rl .ms + .ms { border-top: 1px solid var(--line); }
  .mh { display: flex; align-items: baseline; flex-wrap: wrap; gap: 2px 9px; font-size: 13px; color: var(--ink2); font-family: var(--sans); }
  .mh .md { font-family: var(--serif-en); font-size: 17px; font-weight: 600; color: var(--gold-d); }
  .mh .mq { font-weight: 700; color: var(--ink); }
  .mg { display: grid; grid-template-columns: 24px 1fr; gap: 9px 11px; margin-top: 10px; font-size: 15px; line-height: 1.8;
    letter-spacing: .02em; }
  .mk { box-sizing: border-box; width: 24px; height: 24px; margin-top: 1px; border: 1.5px solid; border-radius: 6px; font-family: var(--sans);
    font-size: 16px; font-weight: 700; line-height: 21px; text-align: center; }
  .mk.x { color: var(--red); background: #fcefed; }
  .mk.o { color: var(--green); background: #eef7f2; }
  .mv { min-width: 0; overflow-wrap: anywhere; }
  .mx b { color: var(--red-d); }
  .mo b { color: #1f6a45; }
  .mw { grid-column: 2; font-size: 14px; color: var(--ink2); }
  .mw i, .mf i { font-style: normal; font-family: var(--sans); font-size: 11.5px; font-weight: 700; letter-spacing: .06em; margin-right: 8px; }
  .mw i { color: var(--mute); }
  .mf { padding: 10px 16px 11px 15px; border-left: 3px solid rgba(163, 125, 69, .55); background: #faf6ec; font-size: 15px; line-height: 1.75; }
  .mf i { color: var(--gold-d); }
  .mf small { font-family: var(--sans); font-size: 12px; color: var(--mute); white-space: nowrap; margin-left: 8px; }
  .mv table.fig { width: 100%; border-collapse: collapse; table-layout: fixed; margin: 6px 0; font-size: 13px; line-height: 1.5; letter-spacing: 0; }
  .mv table.fig td, .mv table.fig th { border: 1px solid var(--line2); background: #fff; padding: 4px; text-align: center;
    vertical-align: middle; font-weight: 400; }
  .mv table.fig th { background: #f3ecdf; font-weight: 700; }
  .mv table.fig td.x, .mv table.fig td.a { border: none; background: none; }
  /* ---- ミスの記録（新しい順）：日付の見出し ---- */
  .dh { margin: 20px 2px 8px; font-family: var(--serif-en); font-size: 21px; font-weight: 600; color: var(--gold-d); }
  section:first-child > .dh { margin-top: 2px; }
  .dh small { font-family: var(--sans); font-size: 12px; font-weight: 400; color: var(--ink2); margin-left: 6px; }
  .none { color: var(--ink2); text-align: center; padding: 28px 0; letter-spacing: .06em; }
  .empty { margin: 26px 0 0; padding: 24px 20px; border-radius: 16px; border: 1px dashed var(--line2); background: var(--card);
    font-size: 14px; line-height: 1.9; color: var(--ink2); }
  .empty b { display: block; margin-bottom: 6px; font-size: 17px; color: var(--ink); }
__LOCKCSS__
  /* 中身の文字（問題集のページの「問題の文字」と同じ） */
  [data-qf=a] #list { font-family: "Shippori Mincho", "Hiragino Mincho ProN", serif; font-weight: 500; }
  [data-qf=c] #list { font-family: "Klee One", serif; }
  [data-qf=d] #list { font-family: "Zen Old Mincho", "Hiragino Mincho ProN", serif; }
  #list b { font-weight: 700; }
  [data-qf=c] #list b { font-weight: 600; }
  @media (min-width: 640px) {
    .cover { padding-bottom: 22px; }
    h1 { font-size: 34px; }
    .sum { padding: 16px 22px; gap: 26px; }
    .sl3 { padding-left: 26px; grid-template-columns: repeat(6, auto); gap: 3px 10px; }
    .sl3 dd { margin-right: 12px; } .sl3 dd:last-child { margin-right: 0; }
    .kh { padding: 13px 20px 11px; font-size: 17px; }
    .rt { font-size: 17px; } .rb { padding: 13px 20px 12px; }
    .ms { padding: 15px 20px 16px; } .mg, .mf { font-size: 16px; } .mw { font-size: 15px; }
    .mv table.fig { font-size: 14px; }
  }
  @media (min-width: 720px) {     /* 絞り込みと見方を横に並べる */
    .tools { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
    .frow .sel { flex: none; } .frow .sel select { font-size: 15px; padding: 8px 26px 8px 14px; }
    .vw { margin-top: 0; min-width: 260px; }
  }
  @media (prefers-reduced-motion: reduce) { .ri::after { transition: none; } }
</style>
</head>
<body>
<header class="cover">
  <div class="wrap">
    <div class="top"><a class="back" href="./">‹ 戻る</a></div>
    <h1 class="disp"><span class="eb">__EN__</span>__NAME__</h1>
    <section class="sum" id="sum" aria-label="ミスの数" hidden>
      <div class="s30">この30日のミス<br><span class="sv"><b id="n30"></b>件</span><span class="sp" id="nPrev"></span></div>
      <dl class="sl3"><dt>これまで</dt><dd><b id="nAll"></b>件</dd><dt>うち__CARELESS__</dt><dd><b id="nCare"></b>件</dd>
        <dt>2回以上のミス</dt><dd><b id="nRep"></b>つ</dd></dl>
    </section>
  </div>
</header>
<main class="wrap">
  <div class="tools" id="tools" hidden>
    <div class="frow">
      <span class="sel"><select id="fSub" aria-label="科目"><option value="">全科目</option></select></span>
      <span class="sel"><select id="fGrp" aria-label="種類"><option value="">全種類</option></select></span>
      <span class="sel"><select id="fPer" aria-label="期間"><option value="">全期間</option><option value="30">この30日</option><option value="90">この90日</option></select></span>
    </div>
    <div class="vw" id="vw" role="group" aria-label="見方"><button type="button" data-v="rule" aria-pressed="true">防ぎ方</button><button
      type="button" data-v="date" aria-pressed="false">ミスの記録</button></div>
  </div>
  <div id="list"></div>
  <div class="empty" id="empty" hidden><b class="disp">まだ記録がありません</b>計算問題などで間違えたら、問題の番号と自分の計算（写真でも文でも）を Claude に送って、「間違いノートに入れて」と伝えてください。</div>
__LOCK__
</main>
<script>
__LOCKJS__
(async function () {
  var D = JSON.parse(await unlockTree() || "null"), $ = function (id) { return document.getElementById(id); };
  if (!D) { $("empty").hidden = false; return; }
  var reduceMotion = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
__DATEJS__
__SLIDEJS__
  // D.misses＝ミス（d＝日付、s＝科目、q＝問題、t＝論点、r＝防ぎ方の id、x＝どう間違えたか、o＝正しくは、w＝原因）。新しい順に並べておく
  var RULE = {}, GRP = {}, ORD = {}, no = 0;
  D.rules.forEach(function (r) { RULE[r.id] = r; });
  D.groups.forEach(function (g) { g[1].forEach(function (k) { GRP[k] = g[0]; ORD[k] = no++; }); });
  D.misses.sort(function (a, b) { return a.d < b.d ? 1 : a.d > b.d ? -1 : b.id - a.id; });
  function esc(s) { return s.replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function kindOf(m) { return RULE[m.r].kind; }
  function md(d) {                // 12/26（300日より前は年も付ける）
    var p = d.split("-");
    return (daysBetween(d, today()) > 300 ? p[0] + "/" : "") + (+p[1]) + "/" + (+p[2]);
  }
  function ago(d) { var n = daysBetween(d, today()); return n <= 0 ? "今日" : n === 1 ? "昨日" : n + "日前"; }
  function since(n) { var t = addDays(today(), 1 - n); return function (m) { return m.d >= t; }; }   // 今日を入れて n 日のうちか
  function byKey(list, key) {     // key ごとにまとめる（出てきた順）
    var o = {}, ks = [];
    list.forEach(function (m) { var k = key(m); if (!o[k]) { o[k] = []; ks.push(k); } o[k].push(m); });
    return ks.map(function (k) { return { k: k, ms: o[k] }; });
  }
  function more(a, b) {           // 件数の多い順（同じなら、最後にしたのが新しい順）
    return b.ms.length - a.ms.length || (a.ms[0].d < b.ms[0].d ? 1 : a.ms[0].d > b.ms[0].d ? -1 : 0);
  }
  // ---- 表紙の件数（絞り込みに関係なく、全部のミスで数える） ----
  function cover() {
    var all = D.misses, t30 = all.filter(since(30)).length, t60 = all.filter(since(60)).length, old = all[all.length - 1].d;
    $("n30").textContent = t30;
    // その前の30日と比べるのは、ノートを60日前には始めていたときだけ（始める前の日は記録がないので、「増えた」ように見えてしまう）。
    // 始めた日＝ページを作った日（D.start）と、いちばん古いミスの日の、遅い方
    $("nPrev").textContent = daysBetween(old > D.start ? old : D.start, today()) >= 59 ? "その前の30日は " + (t60 - t30) + "件" : "";
    $("nAll").textContent = all.length;
    $("nCare").textContent = all.filter(function (m) { return GRP[kindOf(m)] === D.groups[0][0]; }).length;
    $("nRep").textContent = byKey(all, function (m) { return m.r; }).filter(function (g) { return g.ms.length > 1; }).length;
    $("sum").hidden = $("tools").hidden = false;
  }
  // ---- 一覧 ----
  function missHtml(m, day) {     // day＝日付も出す（防ぎ方ごとの一覧）
    return '<div class="ms"><div class="mh">' + (day ? '<span class="md">' + md(m.d) + '</span>' : "") + '<span>' + esc(m.s) +
      '</span><span class="mq">' + esc(m.q) + '</span>' + (m.t ? '<span>' + esc(m.t) + '</span>' : "") + '</div><div class="mg">' +
      '<span class="mk x" role="img" aria-label="どう間違えたか">×</span><div class="mv mx">' + m.x + '</div>' +
      '<span class="mk o" role="img" aria-label="正しくは">○</span><div class="mv mo">' + m.o + '</div>' +
      (m.w ? '<div class="mv mw"><i>原因</i>' + m.w + '</div>' : "") + '</div></div>';
  }
  var total = {};                 // 防ぎ方ごとの回数（絞り込みに関係なく、全部のミスで）
  D.misses.forEach(function (m) { total[m.r] = (total[m.r] || 0) + 1; });
  function byRule(list) {         // 種類（多い順）→ 防ぎ方（多い順）。押すと、その防ぎ方のミスがヌルッと開く
    var kinds = byKey(list, kindOf).sort(function (a, b) { return more(a, b) || ORD[a.k] - ORD[b.k]; });
    return kinds.map(function (k) {
      return '<section class="kc"><h2 class="kh"><span>' + esc(k.k) + '</span><span class="kn"><b>' + k.ms.length + '</b>件</span>' +
        '<i style="width:' + k.ms.length / kinds[0].ms.length * 100 + '%"></i></h2>' +
        byKey(k.ms, function (m) { return m.r; }).sort(more).map(function (g) {
          var n = g.ms.length, subs = byKey(g.ms, function (m) { return m.s; }).map(function (x) { return esc(x.k); });
          return '<div class="rule"><button type="button" class="rb" aria-expanded="false"><span class="rt">' + RULE[g.k].rule + '</span>' +
            '<span class="rn' + (n > 1 ? " many" : "") + '"><b>' + n + '</b>回</span><span class="ri"><span>最後 ' + md(g.ms[0].d) + '（' +
            ago(g.ms[0].d) + '）</span>' + (total[g.k] > n ? '<span>計' + total[g.k] + '回</span>' : "") + '<span>' + subs.join("・") +
            '</span></span></button><div class="rl" hidden>' +
            g.ms.map(function (m) { return missHtml(m, true); }).join("") + '</div></div>';
        }).join("") + '</section>';
    }).join("");
  }
  function byDate(list) {         // 日付（新しい順）→ ミス。防ぎ方も出す
    var W = "日月火水木金土";
    return byKey(list, function (m) { return m.d; }).map(function (g) {
      var p = g.k.split("-");
      return '<section><h2 class="dh">' + md(g.k) + '<small>（' + W.charAt(new Date(+p[0], +p[1] - 1, +p[2]).getDay()) + '）</small></h2>' +
        g.ms.map(function (m) {
          return '<div class="ms1">' + missHtml(m) + '<div class="mf"><i>防ぎ方</i>' + RULE[m.r].rule +
            '<small>' + esc(kindOf(m)) + (total[m.r] > 1 ? "・計" + total[m.r] + "回" : "") + '</small></div></div>';
        }).join("") + '</section>';
    }).join("");
  }
  var sels = { fSub: $("fSub"), fGrp: $("fGrp"), fPer: $("fPer") }, view = "rule";
  function option(sel, v) { var o = document.createElement("option"); o.value = o.textContent = v; sel.appendChild(o); }
  D.subjects.forEach(function (s) { option(sels.fSub, s); });
  D.groups.forEach(function (g) { option(sels.fGrp, g[0]); });
  function render() {
    var s = sels.fSub.value, g = sels.fGrp.value, per = +sels.fPer.value;
    var list = D.misses.filter(function (m) { return (!s || m.s === s) && (!g || GRP[kindOf(m)] === g); });
    if (per) list = list.filter(since(per));
    Object.keys(sels).forEach(function (k) { sels[k].parentNode.classList.toggle("on", sels[k].value !== ""); });
    document.querySelectorAll("#vw button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.v === view)); });
    $("list").innerHTML = list.length ? (view === "rule" ? byRule(list) : byDate(list)) : '<p class="none">該当するミスはありません</p>';
  }
  Object.keys(sels).forEach(function (k) { sels[k].onchange = render; });
  document.querySelectorAll("#vw button").forEach(function (b) { b.onclick = function () { view = b.dataset.v; render(); }; });
  $("list").addEventListener("click", function (e) {
    var b = e.target.closest(".rb");
    if (!b) return;
    var opening = b.getAttribute("aria-expanded") !== "true";
    b.setAttribute("aria-expanded", String(opening));
    slide(b.nextElementSibling, opening);
  });
  var shown = today();            // 件数・「〜日前」を出した日。開いたまま日付が変わったら、アプリに戻ったときに数え直す
  function redraw() {
    if (document.hidden || today() === shown) return;
    shown = today(); cover(); render();
  }
  document.addEventListener("visibilitychange", redraw);
  window.addEventListener("pageshow", redraw);
  cover(); render();
})();
</script>
</body>
</html>
"""


def build_miss():
    """間違いノートのページを作る。元データがなければ前に作った暗号（lock/miss.json）のまま。戻り値はミスの件数"""
    store = LOCK_DIR / f"{MISS['id']}.json"
    src = load_miss()
    if src:
        rules, misses = src
        used = {m["rule"] for m in misses}
        data = {"start": MISS["start"], "groups": MISS_GROUPS, "subjects": [s for s in MISS_SUBJECTS if any(m["subject"] == s for m in misses)],
                "rules": [r for r in rules if r["id"] in used],
                "misses": [{"id": int(m["id"]), "d": m["date"], "s": m["subject"], "q": m["source"], "t": m["topic"], "r": m["rule"],
                            "x": m["what"], "o": m["right"], "w": m["why"]} for m in misses]}
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        enc = encrypt(text) if misses else None
        if enc and decrypt(enc) != text:
            raise SystemExit(f"エラー: {MISS['name']}の暗号を開き直すと中身が合いません")
        LOCK_DIR.mkdir(exist_ok=True)
        store.write_text(json.dumps({"meta": {"n": len(misses)}, "enc": enc}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        n = len(misses)
    elif store.exists():
        d = json.loads(store.read_text(encoding="utf-8"))
        n, enc = d["meta"]["n"], d["enc"]
        print(f"注意: {MISS['name']}の元データ（{DATA / MISS['csv']}）がないので、前に作った中身のまま出します")
    else:
        n, enc = 0, None
    lock = LOCK_HTML.replace("この問題集は、", "このノートは、").replace("__ENC__", json.dumps(enc).replace("</", "<\\/")) if enc else ""
    page = (MISS_HTML.replace("__FONTS__", FONTS).replace("__BASE__", BASE_CSS).replace("__NAME__", MISS["name"]).replace("__EN__", MISS["en"])
            .replace("__BACKCSS__", BACK_CSS).replace("__SELCSS__", SEL_CSS).replace("__LOCKCSS__", LOCK_CSS)
            .replace("__CARELESS__", MISS_GROUPS[0][0]).replace("__LOCKJS__", LOCK_JS.replace("__DONE__", "return html;"))
            .replace("__DATEJS__", DATE_JS).replace("__SLIDEJS__", SLIDE_JS).replace("__LOCK__", lock))
    (BASE / MISS["page"]).write_text(with_version(page), encoding="utf-8")
    print(f"{MISS['name']}: {n}件 → {MISS['page']}（鍵付き）")
    return n


def check_cover():
    """短答要点問題集が、同じ科目の配られた問題集（確認・短答）の問題を全部カバーしているか（出典の src で確かめる）"""
    for tab in TABS:
        sets = tab_sets(tab)
        books = [x for x in sets if x.get("role") == "book" and csv_path(x).exists()]
        yoten = [x for x in sets if x.get("role") == "yoten" and csv_path(x).exists()]
        if not books or not yoten:
            continue
        refs = {r for y in yoten for q in web_qs(load_web(y)[0]) for r in src_refs(q["src"])}
        for b in books:
            miss = [q["no"] for q in web_qs(load_web(b)[0]) if (b["short"], unicodedata.normalize("NFKC", q["no"])) not in refs]
            if miss:
                print(f"注意: {b['name']}の短答要点問題集で、まだカバーしていない{set_name(b)}の問題: " + "、".join(miss))
def check_font():
    # フォントがないと Chrome が黙って別のフォントで印刷してしまうので、先に止める
    if not shutil.which("fc-list"):
        print(f"注意: fc-list がないため {FONT} の有無を確認できません")
        return
    found = subprocess.run(["fc-list", f":family={FONT}"], capture_output=True, text=True).stdout
    if not found.strip():
        raise SystemExit(f"エラー: フォント {FONT} が見つかりません。\n"
                         "  Linux: apt-get install -y fonts-noto-cjk を実行してから、もう一度実行してください。")


def build_set(sub, chrome, tmp):
    """問題集ごとに、ページ・回の PDF（作る問題集だけ）・問題数（counts）を作り、入口ページに出すものを返す
    （{"sub", "lessons": [(回の名前, 問題数)], "n": 問題数, "hs": ID の短い印（ページの並び順）, "pdfs": {回の名前: PDF}}）"""
    if sub.get("lock"):
        return build_locked(sub)
    out, pdfs, counts = [], {}, {}
    pages = 0  # ここまでの回のページ数の合計
    for name, data in load(sub):
        nq = sum(1 for r in data if r[0] not in ("h1", "h2"))
        counts[name] = nq
        out.append((name, nq))
        if not sub["pdf"]:
            print(f"{sub['name']} {set_name(sub)} {name}: {nq}問")
            continue
        fname = f"{sub['pdf']}_{name}.pdf"
        tmp.write_text(render(sub, name, data, pages), encoding="utf-8")
        # --virtual-time-budget: Google Fonts の読み込みを待ってから印刷する
        subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=20000",
                        "--no-pdf-header-footer", f"--print-to-pdf={PDF_DIR / fname}",
                        tmp.as_uri()], check=True, capture_output=True)
        pdf = (PDF_DIR / fname).read_bytes()
        pages += len(re.findall(rb"/Type\s*/Page(?![A-Za-z])", pdf))
        missing = [f for f in ("ShipporiMincho", "CormorantGaramond") if f.encode() not in pdf]
        if missing:
            print(f"注意: {fname} に {'・'.join(missing)} が入っていません（Google Fonts を読み込めず、別のフォントで印刷された）。"
                  "ネットにつながる状態でもう一度実行してください")
        if b"/SMask" in pdf:
            print(f"注意: {fname} に半透明の重なり（SMask）があります。iPad で拡大するとぼやける原因になるので、"
                  "PDF の CSS は不透明な色だけにしてください")
        pdfs[name] = fname
        print(f"{sub['name']} {name}: {nq}問 → pdf/{fname}")
    root, les = load_web(sub)
    n = sum(web_count(x) for x in root)
    build_web(sub, les, web_nodes(root, sub), "", n)
    (BASE / sub["counts"]).write_text(json.dumps(counts, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"sub": sub, "lessons": out, "n": n, "hs": " ".join(hid(i) for i in web_ids(root, sub)), "pdfs": pdfs}


def review_box(link=None):
    """今日の復習と、これから7日間の見込み（中身は画面側で入れる）。link＝押すとその問題集を「今日の復習」で開く"""
    rvt = (f'<a class="rvt" data-fresh data-les="" data-f="today" href="{link}">' if link else '<div class="rvt">')
    end = "</a>" if link else "</div>"
    return (f'  <div class="rv">\n    {rvt}<span class="rl">{"今日の復習" if link else "今日の合計"}</span><span class="rn"><b>–</b>問</span>'
            f'<span class="rw"></span>{end}\n'
            '    <div class="fcw"><div class="fch">これから7日間</div><div class="fc" role="list" aria-label="これから7日間の復習の数"></div></div>\n'
            '  </div>\n')


def set_desc(sub):
    return {"book": "配られた問題集。1問ずつ解いて、○×で復習", "yoten": "問題集を解くための要点。1問ずつ答えを開いて、○×で復習"}.get(
        sub.get("role"), "1問ずつ答えを開いて、○×で復習")


def arc_html(info):
    """前に使っていた問題集：その科目の部分のいちばん下に小さく（ページ・PDF・記録はそのまま残っている）"""
    sub, les = info["sub"], info["lessons"]
    rng = f"{les[0][0]}〜{les[-1][0]}・" if len(les) > 1 else (f"{les[0][0]}・" if les else "")
    return (f'  <a class="arc" data-fresh data-les="" href="{sub["page"]}"><span class="at"><span class="ae">Archive</span>'
            f'これまでの一問一答（{set_name(sub)}）</span><span class="an">{html.escape(rng)}{info["n"]}問 ›</span></a>\n')


def tab_html(tab, infos):
    """入口ページの科目の部分。問題集が1つなら前と同じ形、2つ以上なら問題集ごとのカード＋合計の7日間＋回ごとのピル"""
    sets = [i for i in infos if i["sub"]["tab"] == tab and not i["sub"].get("archive")]
    extra = "".join(arc_html(i) for i in infos if i["sub"]["tab"] == tab and i["sub"].get("archive"))
    head = '  <h2 class="lh"><span class="eb">Lessons</span><span class="disp">授業の回</span><small>選ぶとその回の問題が開きます</small></h2>\n'
    if len(sets) == 1:
        i = sets[0]
        sub = i["sub"]
        items = []
        for name, nq in i["lessons"]:
            pdf = i["pdfs"].get(name)
            items.append(f'    <li data-name="{html.escape(name)}"><a class="lm" data-fresh data-les="{html.escape(name)}" href="{sub["page"]}">'
                         f'<span class="ln">{lesson_no(name)}</span><span class="lt"><span class="lname disp">{lesson_html(name)}</span>'
                         f'<span class="n">{nq}問</span></span></a>'
                         + (f'<a class="lpw" data-pdf href="pdf/{html.escape(pdf)}" aria-label="{html.escape(name)}の PDF">'
                            '<span class="lp">PDF</span></a>' if pdf else '') + '</li>')
        feat = (f'  <a class="feat" data-fresh data-les="" href="{sub["page"]}"><span class="fe">{html.escape(sub.get("set_en", "Web Review"))}</span>'
                f'<span class="ft disp">{sub["name"]} <span class="nw">{set_html(sub)}</span></span>'
                f'<span class="fd">{set_desc(sub)}</span><span class="fn"><b>{i["n"]}</b>問</span></a>\n')
        lst = ('  <ul class="les">\n' + "\n".join(items) + '\n  </ul>\n') if items else '  <p class="empty">まだ問題がありません</p>\n'
        return (f'<section class="only" data-sub="{tab}" data-counts="{sub["counts"]}" data-cloud="{sub["cloud"]}" '
                f'data-marks="{sub["ls"]}-toc-marks" data-q="{i["hs"]}">\n{feat}{review_box(sub["page"])}{head}{lst}{extra}</section>\n')
    # 問題集が2つ以上：問題集ごとのカード（押すとその問題集、下の帯は今日の復習）
    cards = []
    for k, i in enumerate(sets):
        sub = i["sub"]
        cards.append(f'  <div class="setc" data-q="{i["hs"]}" data-cloud="{sub["cloud"]}" data-marks="{sub["ls"]}-toc-marks">\n'
                     f'    <a class="sm" data-fresh data-les="" href="{sub["page"]}"><span class="fe">{html.escape(sub.get("set_en", "Web Review"))}</span>'
                     f'<span class="ft disp">{set_html(sub)}</span><span class="fd">{set_desc(sub)}</span>'
                     f'<span class="fn"><b>{i["n"]}</b>問</span></a>\n'
                     f'    <a class="st" data-fresh data-les="" data-f="today" href="{sub["page"]}"><span class="stl">今日の復習</span>'
                     '<span class="stn"><b>–</b>問</span><span class="stw"></span></a>\n  </div>\n')
    # 回ごと：その回の問題がある問題集のピル（押すとその問題集のその回）
    names = list(dict.fromkeys(name for i in sets for name, _ in i["lessons"]))
    rows = []
    for name in names:
        pills = "".join(
            f'<a class="lpl" data-fresh data-les="{html.escape(name)}" href="{i["sub"]["page"]}" data-counts="{i["sub"]["counts"]}" '
            f'data-name="{html.escape(name)}">{html.escape(i["sub"]["short"])}<b class="n">{nq}</b></a>'
            for i in sets for nm, nq in i["lessons"] if nm == name)
        rows.append(f'    <li class="mx"><span class="ln">{lesson_no(name)}</span><span class="lt"><span class="lname disp">{lesson_html(name)}</span></span>'
                    f'<span class="lps">{pills}</span></li>')
    lst = ('  <ul class="les mxl">\n' + "\n".join(rows) + '\n  </ul>\n') if rows else '  <p class="empty">まだ問題がありません</p>\n'
    return (f'<section class="only multi" data-sub="{tab}">\n' + "".join(cards) + review_box() + head + lst + extra + '</section>\n')


def main():
    check_font()
    chrome = next(c for c in ["google-chrome", "chromium", "chromium-browser",
                              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
                  if shutil.which(c) or pathlib.Path(c).exists())
    if PDF_DIR.exists():
        shutil.rmtree(PDF_DIR)  # 消した回の PDF が残らないように作り直す
    PDF_DIR.mkdir()
    tmp = BASE / "kigyoho.html"
    infos = [build_set(x, chrome, tmp) for x in SUBJECTS]
    if tmp.exists():
        tmp.unlink()
    check_cover()
    miss_n = build_miss()
    sections = "".join(tab_html(t, infos) for t in TABS)
    first = {t: tab_sets(t)[0] for t in TABS}  # タブの名前・英字（その科目の最初の問題集から）
    # 科目の切り替え：選んでいる科目（<html data-sub>）の部分だけを出し、タブの文字を紺にする。
    # 金の下地は .ind（JS で滑らせる）。JS が動かないとき（.subj に ready が付かないとき）だけ、タブそのものを金色にする
    subcss = "".join(
        f'  html[data-sub="{x["id"]}"] .only:not([data-sub="{x["id"]}"]) {{ display: none; }}\n'
        f'  html[data-sub="{x["id"]}"] .subj button[data-sub="{x["id"]}"] {{ color: #1b2644; }}\n'
        f'  html[data-sub="{x["id"]}"] .subj:not(.ready) button[data-sub="{x["id"]}"] {{'
        ' background: linear-gradient(135deg, #efd8a2 0%, #d0a865 100%); box-shadow: 0 4px 12px rgba(0, 0, 0, .18); }\n'
        for x in [{"id": t} for t in TABS])
    tabs = "".join(f'<button class="disp" data-sub="{t}">{first[t]["name"]}<span class="bd" hidden></span></button>' for t in TABS)
    en = "".join(f'<span class="eb only" data-sub="{t}">{first[t]["en"]}</span>' for t in TABS)
    name = "".join(f'<span class="only" data-sub="{t}">{first[t]["name"]}</span>' for t in TABS)
    # 表紙のタイトルの小さい字：その科目の問題集の名前（1つなら web確認問題など、2つ以上なら「問題集」）
    sets = "".join(f'<span class="only" data-sub="{t}">{html.escape(set_name(tab_sets(t)[0]) if len(tab_sets(t)) == 1 else "問題集")}</span>'
                   for t in TABS)
    page = (INDEX.replace("__FONTS__", FONTS).replace("__BASE__", BASE_CSS)
            .replace("__SUBIDS__", json.dumps(TABS)).replace("__SUBDEF__", json.dumps(DEFAULT_SUB)).replace("__SUBCSS__", subcss)
            .replace("__SUBEN__", en).replace("__SUBNAME__", name).replace("__SUBSET__", sets).replace("__TABS__", tabs)
            .replace("__MISSPAGE__", MISS["page"]).replace("__MISSNAME__", MISS["name"]).replace("__MISSN__", f"<b>{miss_n}</b>" if miss_n else "")
            .replace("__SECTIONS__", sections).replace("__SRJS__", sr_js()))
    (BASE / "index.html").write_text(with_version(page), encoding="utf-8")
    print("ok")


if __name__ == "__main__":
    main()
