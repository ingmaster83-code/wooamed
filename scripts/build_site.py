# -*- coding: utf-8 -*-
"""우아의료기기 정적 사이트 생성기 → _site/.  사용: python scripts/build_site.py  (data/items.json.gz 필요)"""
import sys, json, gzip, re, shutil, time, collections, pathlib
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *

D = json.loads(gzip.decompress((ROOT / "data" / "items.json.gz").read_bytes()).decode("utf-8"))
F = D["fields"]
ROWS = [dict(zip(F, r)) for r in D["items"]]
ASOF = time.strftime("%Y-%m-%d", time.localtime((ROOT / "data" / "items.json.gz").stat().st_mtime)) if not (ROOT / "data" / "asof.txt").exists() else (ROOT / "data" / "asof.txt").read_text().strip()

def dtf(s): return "%s.%s.%s" % (s[:4], s[4:6], s[6:8]) if len(s) >= 8 else s
def gr(g): return "%s등급" % g if g in ("1", "2", "3", "4") else "등급 미표시"
def kind(no):
    """허가번호 앞글자: 제/수 + 허(허가)·인(인증)·신(신고)"""
    m = re.search(r"(제|수)\s*(허|인|신)", no)
    if not m: return ""
    return ("제조" if m.group(1) == "제" else "수입") + " " + {"허": "허가", "인": "인증", "신": "신고"}[m.group(2)]
def code(a): return a["MEA_CLASS_NO"].split("(")[0].strip()
def models(a): return a["TYPE_NAME"]

for a in ROWS:
    a["live"] = not a["RTRCN_DSCTN_DT"]
LIVE = [a for a in ROWS if a["live"]]

GRP = collections.defaultdict(list)          # (업체, 품목) → 유효·취하 전체
for a in ROWS: GRP[(a["ENTRPS"], a["PRDUCT"])].append(a)
KEYS = sorted((k for k, v in GRP.items() if any(a["live"] for a in v) and k[0] and k[1]))
for v in GRP.values(): v.sort(key=lambda a: (a["live"], a["PRMISN_DT"]), reverse=True)

BY_CO = collections.defaultdict(list); BY_NM = collections.defaultdict(list); BY_CL = collections.defaultdict(list)
for k in KEYS:
    BY_CO[k[0]].append(k); BY_NM[k[1]].append(k)
    for c in {code(a) for a in GRP[k] if a["live"] and code(a)}: BY_CL[c].append(k)
NLIVE = {k: sum(a["live"] for a in GRP[k]) for k in KEYS}
LAST = {k: max(a["PRMISN_DT"] for a in GRP[k] if a["live"]) for k in KEYS}

cs, ns, gs, ls = Slugger(), Slugger(), Slugger(), Slugger()
COS = {c: cs(c) for c in sorted(BY_CO, key=lambda c: (-len(BY_CO[c]), c))}
NMS = {n: ns(n) for n in sorted(BY_NM, key=lambda n: (-len(BY_NM[n]), n))}
CLS = {c: ls(c) for c in sorted(BY_CL)}
# 업체×품목 주소는 이름이 아니라 업체+품목 조합의 고정 순서에서 만든다
GS = {k: gs("%s %s" % (k[1], k[0]), 70) for k in KEYS}

def gpath(k): return "/product/%s/" % GS[k]
def cpath(c): return "/company/%s/" % COS[c]
def npath(n): return "/item/%s/" % NMS[n]
def lpath(c): return "/class/%s/" % CLS[c]
def alink(u, t): return '<a href="%s">%s</a>' % (u, esc(t))

def common_of(keys, field, n=1):
    c = collections.Counter(a[field] for k in keys for a in GRP[k] if a["live"] and a[field])
    return c.most_common(n)

# 분류번호의 대표 품목명
CLNAME = {c: collections.Counter(k[1] for k in v).most_common(1)[0][0] for c, v in BY_CL.items()}

def page_group(k):
    co, name = k
    v = GRP[k]; live = [a for a in v if a["live"]]; dead = [a for a in v if not a["live"]]
    grades = sorted({a["GRADE"] for a in live if a["GRADE"] in ("1", "2", "3", "4")})
    purp = next((a["USE_PURPS"] for a in live if a["USE_PURPS"]), "")
    first, last = min(a["PRMISN_DT"] for a in v), LAST[k]
    kinds = collections.Counter(kind(a["PRDUCT_PRMISN_NO"]) for a in live if kind(a["PRDUCT_PRMISN_NO"]))
    codes = sorted({code(a) for a in live if code(a) in CLS})
    makers = sorted({a["MANUF_NM"] for a in live if a["MANUF_NM"] and a["MANUF_NM"] != co})[:8]
    others = [x for x in BY_NM[name] if x != k]
    others.sort(key=lambda x: LAST[x], reverse=True)
    intro = (f"<b>{esc(co)}</b>의 <b>{esc(name)}</b> 품목허가 정보입니다. 유효한 허가(인증·신고 포함)는 {len(live):,}건"
             f"{('이고 ' + '·'.join(gr(g) for g in grades) + ' 의료기기') if grades else ''}입니다. "
             f"{('가장 최근 허가일은 ' + dtf(last) + ', 처음 허가일은 ' + dtf(first) + '입니다. ') if first != last else '허가일은 ' + dtf(last) + '입니다. '}"
             f"{('구분은 ' + ', '.join('%s %d건' % (t, n) for t, n in kinds.most_common()) + '입니다.') if kinds else ''}")
    def row(a):
        return [esc(a["PRDUCT_PRMISN_NO"]), dtf(a["PRMISN_DT"]), gr(a["GRADE"]), esc(models(a)) or "-"]
    body = head("%s — %s 허가 정보" % (esc(name), esc(co)), "허가번호·등급·사용목적·모델명") + lead(intro) + ad()
    if purp: body += h2("🎯 사용목적") + lead(esc(purp))
    body += h2("📋 유효한 허가 목록") + table(["허가번호", "허가일", "등급", "모델명"], [row(a) for a in live[:100]])
    if len(live) > 100: body += '<p class="note">최근 100건만 표시했습니다(전체 %s건).</p>' % num(len(live))
    info = []
    if makers: info.append(["제조원", esc(", ".join(makers))])
    if codes: info.append(["분류번호", " ".join(alink(lpath(c), c) for c in codes[:6])])
    info.append(["품목명", alink(npath(name), name)])
    info.append(["업체", alink(cpath(co), co)])
    body += h2("ℹ️ 관련 정보") + table(["항목", "내용"], info)
    if dead:
        body += h2("🗂️ 취하·취소된 허가 %d건" % len(dead)) + table(["허가번호", "허가일", "취하·취소일"],
                [[esc(a["PRDUCT_PRMISN_NO"]), dtf(a["PRMISN_DT"]), dtf(a["RTRCN_DSCTN_DT"])] for a in dead[:20]])
    if others:
        body += h2("🔁 같은 품목(%s)의 다른 업체" % esc(name)) + table(["업체", "유효 허가", "최근 허가일"],
                [[alink(gpath(x), x[0]), num(NLIVE[x]), dtf(LAST[x])] for x in others[:10]], (1,))
    same = [x for x in BY_CO[co] if x != k]
    same.sort(key=lambda x: LAST[x], reverse=True)
    if same:
        body += h2("🏭 %s의 다른 품목" % esc(co)) + chips([(x[1], gpath(x)) for x in same[:12]])
    body += note()
    p = gpath(k)
    page(p, "%s %s — 의료기기 허가번호·등급·모델명" % (co, name),
         "%s의 %s 의료기기 허가 %d건. %s 사용목적: %s" % (co, name, len(live), ", ".join(gr(g) for g in grades), purp[:60]),
         body, crumbs=[("홈", "/"), ("품목별", "/item/"), (name, npath(name)), (co, p)], prio="0.4")

def group_rows(keys, mode):
    out = []
    for k in keys:
        first = alink(gpath(k), k[0] if mode == "co" else k[1])
        row = [first] if mode != "full" else [alink(gpath(k), k[1]), alink(cpath(k[0]), k[0])]
        out.append(row + [num(NLIVE[k]), dtf(LAST[k])])
    return out

def page_name(n):
    keys = sorted(BY_NM[n], key=lambda k: LAST[k], reverse=True)
    total = sum(NLIVE[k] for k in keys)
    purp = common_of(keys, "USE_PURPS"); grade = common_of(keys, "GRADE", 4)
    codes = [c for c, _ in collections.Counter(code(a) for k in keys for a in GRP[k] if a["live"] and code(a) in CLS).most_common(6)]
    gtext = ", ".join("%s %s건" % (gr(g), num(c)) for g, c in grade if g in ("1", "2", "3", "4"))
    def render(part, i, tot, nav, path):
        body = head("%s 허가 업체 %s곳" % (esc(n), num(len(keys))), "의료기기 품목별 업체·제품")
        if i == 1:
            body += lead("<b>%s</b>은(는) 업체 %s곳이 유효한 허가 %s건을 가지고 있는 의료기기 품목입니다%s." % (esc(n), num(len(keys)), num(total), (" (" + gtext + ")") if gtext else ""))
            if purp: body += h2("🎯 가장 많이 쓰인 사용목적") + lead(esc(purp[0][0]))
            if codes: body += chips([("분류번호 " + c, lpath(c)) for c in codes])
        body += ad() + table(["업체", "유효 허가", "최근 허가일"], group_rows(part, "co"), (1,)) + nav + note()
        page(path, "%s 의료기기 허가 업체 %s곳%s" % (n, num(len(keys)), "" if i == 1 else " (%d쪽)" % i),
             "%s 의료기기를 허가받은 업체 %s곳과 허가 %s건, 등급, 사용목적." % (n, num(len(keys)), num(total)),
             body, faq=[("%s은(는) 몇 등급 의료기기인가요?" % n, "허가 자료상 %s입니다." % gtext)] if i == 1 and gtext else None,
             crumbs=[("홈", "/"), ("품목별", "/item/"), (n, npath(n))], prio="0.6", coupang=False)
    paged(npath(n), keys, 100, render)

def page_company(c):
    keys = sorted(BY_CO[c], key=lambda k: LAST[k], reverse=True)
    total = sum(NLIVE[k] for k in keys)
    top = ", ".join(k[1] for k in sorted(keys, key=lambda k: -NLIVE[k])[:3])
    def render(part, i, tot, nav, path):
        body = head("%s 의료기기 %s개 품목" % (esc(c), num(len(keys))), "업체별 허가 품목")
        if i == 1: body += lead("<b>%s</b>은(는) 의료기기 %s개 품목에 유효한 허가 %s건이 있습니다. 허가 건수가 많은 품목은 %s입니다." % (esc(c), num(len(keys)), num(total), esc(top)))
        body += ad() + table(["품목", "유효 허가", "최근 허가일"], group_rows(part, "nm"), (1,)) + nav + note()
        page(path, "%s 의료기기 허가 품목 %s개%s" % (c, num(len(keys)), "" if i == 1 else " (%d쪽)" % i),
             "%s이(가) 허가받은 의료기기 %s개 품목(%s 등)." % (c, num(len(keys)), top[:60]), body,
             crumbs=[("홈", "/"), ("업체별", "/company/"), (c, cpath(c))], prio="0.5")
    paged(cpath(c), keys, 100, render)

def page_class(c):
    keys = sorted(BY_CL[c], key=lambda k: LAST[k], reverse=True)
    names = collections.Counter(k[1] for k in keys).most_common(8)
    purp = common_of(keys, "USE_PURPS")
    def render(part, i, tot, nav, path):
        body = head("의료기기 분류번호 %s — %s" % (esc(c), esc(CLNAME[c])), "같은 분류번호의 제품")
        if i == 1:
            body += lead("분류번호 <b>%s</b>에는 업체·품목 %s건이 있으며 대표 품목은 %s입니다." % (esc(c), num(len(keys)), esc(CLNAME[c])))
            if purp: body += h2("🎯 사용목적") + lead(esc(purp[0][0]))
            body += chips([("%s %d" % (n, m), npath(n)) for n, m in names])
        body += ad() + table(["품목", "업체", "유효 허가", "최근 허가일"], group_rows(part, "full"), (2,)) + nav + note()
        page(path, "분류번호 %s %s 의료기기 목록%s" % (c, CLNAME[c], "" if i == 1 else " (%d쪽)" % i),
             "의료기기 분류번호 %s(%s)의 업체·제품 %s건과 사용목적." % (c, CLNAME[c], num(len(keys))), body,
             crumbs=[("홈", "/"), ("분류별", "/class/"), (c, lpath(c))], prio="0.4")
    paged(lpath(c), keys, 100, render)

GROUPS = {"A": "기구·기계", "B": "의료용품", "C": "치과재료", "D": "체외진단", "E": "디지털의료기기", "F": "디지털의료기기"}

def hubs():
    names = sorted(BY_NM, key=lambda n: (-len(BY_NM[n]), n))
    def rn(part, i, tot, nav, path):
        body = head("의료기기 품목별 %s종" % num(len(names)), "허가 업체가 많은 순") + lead("의료기기 품목명별로 허가받은 업체를 모았습니다.") + search_box("품목명·업체명 검색") + ad() + \
            table(["품목", "업체 수"], [[alink(npath(n), n), num(len(BY_NM[n]))] for n in part], (1,)) + nav + note()
        page(path, "의료기기 품목 목록 %s종%s" % (num(len(names)), "" if i == 1 else " (%d쪽)" % i), "의료기기 품목 %s종과 품목별 허가 업체 수." % num(len(names)),
             body, crumbs=[("홈", "/"), ("품목별", "/item/")], prio="0.8", coupang=i == 1)
    paged("/item/", names, 300, rn)
    cos = sorted(BY_CO, key=lambda c: (-len(BY_CO[c]), c))
    def rc(part, i, tot, nav, path):
        body = head("의료기기 업체 %s곳" % num(len(cos)), "허가 품목이 많은 순") + lead("유효한 의료기기 허가가 있는 업체입니다.") + search_box("업체명·품목명 검색") + ad() + \
            table(["업체", "품목 수"], [[alink(cpath(c), c), num(len(BY_CO[c]))] for c in part], (1,)) + nav + note()
        page(path, "의료기기 업체 목록 %s곳%s" % (num(len(cos)), "" if i == 1 else " (%d쪽)" % i), "의료기기 허가 업체 %s곳과 업체별 품목 수." % num(len(cos)),
             body, crumbs=[("홈", "/"), ("업체별", "/company/")], prio="0.7", coupang=i == 1)
    paged("/company/", cos, 300, rc)
    codes = sorted(BY_CL)
    def rl(part, i, tot, nav, path):
        body = head("의료기기 분류번호 %s개" % num(len(codes)), "A 기구·기계 · B 의료용품 · C 치과재료 · D 체외진단") + ad() + \
            table(["분류번호", "구분", "대표 품목", "업체·품목"], [[alink(lpath(c), c), GROUPS.get(c[:1], "기타"), esc(CLNAME[c]), num(len(BY_CL[c]))] for c in part], (3,)) + nav + note()
        page(path, "의료기기 분류번호 목록%s" % ("" if i == 1 else " (%d쪽)" % i), "의료기기 분류번호 %s개와 대표 품목." % num(len(codes)),
             body, crumbs=[("홈", "/"), ("분류별", "/class/")], prio="0.6")
    paged("/class/", codes, 300, rl)

def guide():
    items = [("의료기기 등급이란?", "인체에 미치는 위해 정도에 따라 1~4등급으로 나눕니다. 숫자가 클수록 위해도가 높아 더 까다로운 심사를 받습니다. 1등급은 위해성이 거의 없는 기기, 4등급은 고도의 위해성을 가진 기기입니다."),
             ("허가·인증·신고의 차이", "위해도가 낮은 제품은 신고, 중간 단계는 인증, 높은 제품은 식약처 허가를 받는 것이 일반적입니다. 허가번호의 ‘제’는 제조, ‘수’는 수입을 뜻하고 ‘허·인·신’은 각각 허가·인증·신고를 뜻합니다."),
             ("제품 확인 방법", "제품 포장과 설명서의 허가번호를 확인하고 식약처 의료기기안심책방에서 같은 번호의 품목명·업체명과 일치하는지 대조하세요."),
             ("이상사례가 생기면", "사용을 중단하고 의료기관의 진료를 받으세요. 의료기기 이상사례는 식약처에 보고할 수 있습니다.")]
    body = head("의료기기 등급과 허가번호 읽는 법") + lead("의료기기를 확인할 때 알아 두면 좋은 내용입니다.") + ad() + "".join(h2(t) + lead(d) for t, d in items) + note()
    page("/guide/", "의료기기 등급(1~4등급)과 허가번호 읽는 법", "의료기기 1~4등급의 차이, 허가·인증·신고, 허가번호 읽는 법.", body,
         faq=[("의료기기 1등급과 4등급의 차이는?", "1등급은 위해성이 거의 없는 기기이고 4등급은 고도의 위해성을 가진 기기입니다."), ("허가번호의 ‘수인’은 무슨 뜻인가요?", "수입 인증을 뜻합니다.")],
         crumbs=[("홈", "/"), ("등급 안내", "/guide/")], prio="0.7")

def home():
    recent = sorted(KEYS, key=lambda k: LAST[k], reverse=True)[:15]
    body = ('<div class="hero"><h1>%s 의료기기 %s건 — 허가번호·등급·사용목적</h1><p>식약처에 허가·인증·신고된 의료기기를 업체와 품목으로 찾아보세요.</p></div>' % (EMOJI, num(len(LIVE)))) + \
        search_box("품목명·업체명 검색 (예: 콘택트렌즈)") + ad() + \
        '<div class="card-grid"><a class="card" href="/item/"><b>📦 품목별</b><span>%s종</span></a><a class="card" href="/company/"><b>🏭 업체별</b><span>%s곳</span></a><a class="card" href="/class/"><b>🗂️ 분류번호별</b><span>%s개</span></a><a class="card" href="/guide/"><b>📖 등급 안내</b><span>1~4등급·허가번호</span></a></div>' % (num(len(BY_NM)), num(len(BY_CO)), num(len(BY_CL))) + \
        h2("🆕 최근 허가") + table(["품목", "업체", "유효 허가", "최근 허가일"], group_rows(recent, "full"), (2,)) + \
        lead("우아의료기기는 식품의약품안전처 의료기기 품목허가 정보 %s건 가운데 유효한 %s건을 업체·품목·분류번호로 정리한 사이트입니다(%s 수집)." % (num(len(ROWS)), num(len(LIVE)), ASOF)) + note()
    page("/", "우아의료기기 — 의료기기 허가번호·등급·업체 검색", "식약처 허가 의료기기 %s건의 허가번호, 등급, 사용목적, 모델명, 업체를 검색하세요." % num(len(LIVE)), body,
         faq=[("의료기기 허가 정보는 어디서 가져오나요?", "식품의약품안전처가 공공데이터포털에 공개한 의료기기 품목허가 정보를 사용합니다."), ("취하·취소된 제품도 나오나요?", "유효한 허가가 함께 있는 업체·품목 페이지에는 취하·취소 이력을 따로 표시합니다.")], prio="1.0", coupang=True)

def main():
    t0 = time.time()
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir()
    home(); hubs(); guide()
    for i, k in enumerate(KEYS):
        page_group(k)
        if i % 10000 == 0: print(" product", i, round(time.time() - t0), "s", flush=True)
    for n in NMS: page_name(n)
    for c in COS: page_company(c)
    for c in CLS: page_class(c)
    index = [[n, "품목 · 업체 %d" % len(BY_NM[n]), npath(n)] for n in NMS] + [[c, "업체 · 품목 %d" % len(BY_CO[c]), cpath(c)] for c in COS]
    static_files(index, h2("📚 출처") + lead("식품의약품안전처 ‘의료기기 품목허가 정보’(공공데이터포털 15057456)의 %s건을 %s에 수집했습니다. 사업자등록번호는 싣지 않습니다." % (num(len(ROWS)), ASOF)) +
                 h2("🧭 정리 방법") + lead("같은 업체의 같은 품목명 허가를 한 페이지로 묶었습니다. 취하·취소일이 있는 허가는 유효 목록에서 뺐고, 유효한 허가가 하나도 없는 업체·품목은 페이지를 만들지 않았습니다.") +
                 h2("⚠️ 한계") + lead(DISCLAIMER))
    write_sitemaps()
    print("pages", len(WRITTEN), "elapsed", round(time.time() - t0), "s")
    verify()

if __name__ == "__main__":
    main()
