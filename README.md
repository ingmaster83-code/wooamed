# 우아의료기기 (wooamed.wooahouse.com)
식약처 의료기기 품목허가 정보(15057456, MdlpPrdlstPrmisnInfoService06/getMdlpPrdlstPrmisnItem05) 기반 정적 사이트.
- 수집: `DATA_GO_KR_API_KEY` 환경변수 + `python scripts/fetch.py` (약 430회 호출) → `data/items.json.gz` 커밋, `data/asof.txt`에 수집일
- 생성: `python scripts/build_site.py` → `_site/` (약 5.4만 페이지, 570MB). 끝에 표본 링크 검증
- 유효한 허가만 업체×품목으로 묶는다. 사업자등록번호는 싣지 않는다. 추천·효능 표현 금지
