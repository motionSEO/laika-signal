# 글꼴

모두 SIL Open Font License 1.1 글꼴이에요. 같은 이름(Reserved Font Name)으로 고쳐 배포하지 않는 한 자유롭게 쓸 수 있어요.

| 파일 | 글꼴 | 쓰는 곳 |
|---|---|---|
| Pretendard-*.otf | Pretendard (OFL-LICENSE.txt) | 기록지 출력 (card.py) |
| Anton.woff2 | Anton (Vernon Adams) | 아이패드 화면 영화 제목 · 카운트다운 |
| BebasNeue.woff2 | Bebas Neue (Dharma Type) | 필름 가장자리 글자 |
| CourierPrime-*.woff2 | Courier Prime (Quote-Unquote Apps) | 작은 영문 표기 |
| SongMyung.subset.woff2 | Song Myung (JIKJISOFT) | 질문 문장 · 안내 제목 |
| DoHyeon.subset.woff2 | Do Hyeon (Woowa Brothers) | 버튼 · 안내 문구 |

`.subset.woff2` 는 pen.html 에 쓰인 글자만 남긴 파일이에요. pen.html 의 한글 문구를 바꾸면 새 글자가 기본 글꼴로 보이니, 그때는 다시 만들어 주세요:

    pyftsubset SongMyung-Regular.ttf --text-file=pen.html --flavor=woff2 --output-file=SongMyung.subset.woff2

## 저작권 표시 (각 글꼴 파일에 들어 있는 문구)

- Anton-Regular: Copyright 2020 The Anton Project Authors (https://github.com/googlefonts/AntonFont.git)
- BebasNeue-Regular: Copyright 2019 The Bebas Neue Project Authors (https://github.com/dharmatype/Bebas-Neue)
- CourierPrime-Regular: Copyright 2015 The Courier Prime Project Authors (https://github.com/quoteunquoteapps/CourierPrime).
- SongMyung-Regular: Copyright 2018 The Song Myung Project Authors
- DoHyeon-Regular: Copyright 2018 The Do Hyeon Project Authors

라이선스 전문은 `OFL-LICENSE.txt` 와 같은 SIL Open Font License 1.1 이에요.
