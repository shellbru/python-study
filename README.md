# python-study

## jscompanymall.net 제품 크롤러

`https://www.jscompanymall.net/` 의 제품 목록을 크롤링하여 **제품명 / 분류 / 가격** 으로 정리해 CSV(`products.csv`)로 저장합니다.

### 설치

```bash
pip install -r requirements.txt
```

### 실행

```bash
python scrape_jscompanymall.py
```

실행 결과:

- 콘솔에 카테고리별 수집 개수가 출력됩니다.
- 같은 폴더에 `products.csv` 파일이 생성됩니다 (UTF-8 BOM, Excel 호환).

### 동작 방식

1. 홈페이지에서 카테고리 링크를 자동 탐색 (`/category/...`, `cate_no=`, `cateCd=` 패턴).
2. 각 카테고리 목록 페이지에서 제품 블록을 파싱 (Cafe24 / 일반 쇼핑몰 셀렉터를 차례로 시도).
3. 페이지네이션을 따라가며 모든 페이지를 수집.
4. `(제품명, 분류)` 기준으로 중복 제거 후 CSV 저장.

### 참고

- 사이트의 robots.txt 및 이용약관을 준수해 주세요.
- 사이트 구조가 변경되면 `extract_products_from_listing()` 의 셀렉터 조정이 필요할 수 있습니다.
- 요청 간 0.5초 딜레이가 기본 적용되어 있습니다 (`REQUEST_DELAY`).
