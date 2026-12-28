# -*- coding: utf-8 -*-
"""의료기기 품목허가 전체 수집 → data/items.json.gz  (500건씩 약 430회 호출)
사용: DATA_GO_KR_API_KEY=... python scripts/fetch.py"""
import sys, json, gzip, math, pathlib, concurrent.futures as cf
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from api import call

ROOT = pathlib.Path(__file__).resolve().parent.parent
OP = "1471000/MdlpPrdlstPrmisnInfoService06/getMdlpPrdlstPrmisnItem05"
# 저장 순서 (BRNO=사업자번호는 저장하지 않는다)
FIELDS = ["ENTRPS", "PRDUCT", "GRADE", "PRDUCT_PRMISN_NO", "PRMISN_DT", "USE_PURPS", "MEA_CLASS_NO",
          "TYPE_NAME", "RTRCN_DSCTN_DT", "MNFT_CLNT_NM", "MANUF_NM", "MDEQ_PRDLST_SN"]
ROWS = 500

def page(n):
    body = json.loads(call(OP, pageNo=n, numOfRows=ROWS, type="json"))["body"]
    rows = []
    for it in body.get("items") or []:
        x = it.get("item", it)
        rows.append([(x.get(f) or "").strip() if isinstance(x.get(f), str) else (x.get(f) or "") for f in FIELDS])
    return int(body["totalCount"]), rows

def main():
    total, first = page(1)
    pages = math.ceil(total / ROWS)
    out = {1: first}
    print("total", total, "pages", pages, flush=True)
    with cf.ThreadPoolExecutor(6) as ex:
        futs = {ex.submit(page, n): n for n in range(2, pages + 1)}
        for i, f in enumerate(cf.as_completed(futs), 1):
            out[futs[f]] = f.result()[1]
            if i % 50 == 0:
                print(" ", i, "/", pages - 1, flush=True)
    seen, items = set(), []
    for n in sorted(out):
        for r in out[n]:
            k = (r[11], r[3])
            if k not in seen:
                seen.add(k)
                items.append(r)
    if len(items) < total * 0.98:
        raise SystemExit("수집 부족: %d / %d" % (len(items), total))
    (ROOT / "data").mkdir(exist_ok=True)
    blob = json.dumps({"fields": FIELDS, "items": items}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    (ROOT / "data" / "items.json.gz").write_bytes(gzip.compress(blob, 9, mtime=0))
    print("saved", len(items), "gz bytes", (ROOT / "data" / "items.json.gz").stat().st_size)

if __name__ == "__main__":
    main()
