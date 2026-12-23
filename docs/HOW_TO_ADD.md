# 작품 추가 안내 (`docs/`)

## 새 소설 추가하기
1. 본문 파일(제목 줄 제외, 순수 본문)을 `docs/stories/<영문이름>.txt`에 넣습니다.
2. 정사각형(`1:1`) 미니멀 선화 썸네일 이미지를 `docs/thumbs/<영문이름>.jpg`에 넣습니다.
3. `docs/archive.json`의 `"posts"` 배열에 아래 항목을 추가합니다(`"footnote"`는 참고 서지가 필요할 때만 선택 기재).

```json
{
  "id": "example-slug",
  "title": "소설 제목",
  "file": "stories/example-slug.txt",
  "thumb": "thumbs/example-slug.jpg",
  "prompt": "본문·각주 최하단에 표시할 원 입력 프롬프트(선택)"
}
```

4. 로컬 `file:///` 미리보기까지 동기화하려면 아래 명령을 실행합니다(GitHub Pages에서는 생략 가능):
   ```powershell
   python -X utf8 -I -B docs/build_bundle.py
   ```
