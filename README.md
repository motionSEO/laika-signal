# 라이카 시그널

라이카시네마 관람 전 경험 '라이카 시그널'.
관객이 아이패드에 애플펜슬로 "이 영화가 나에게 ____ 영화였으면"의 빈칸을 쓰면,
AI(Gemini)가 손글씨를 읽고 기대의 감정 결을 나눈 뒤,
가장 가까운 영화 대사와 흑백 장면을 4×6 인화지 기록지로 출력합니다.

```
[아이패드 6세대 + 애플펜슬]  손글씨 → 송신
        │ 같은 와이파이
        ▼
[Windows 노트북  server.py]  Gemini 로 글씨 읽기·감정 분석 → 대사 고르기 → 기록지 이미지 → 자동 인쇄
        │ 와이파이
        ▼
[캐논 SELPHY CP1300]  4×6 기록지 출력 (약 50초)
```

글씨를 읽지 못하면 인쇄하지 않고 아이패드 화면에서 다시 써 달라고 안내합니다. (인화지 절약)

---

## 전시 세팅 (Windows)

### 0. 준비물
- 캐논 SELPHY CP1300 + 잉크/인화지 세트 **KP-108IN** (4×6 / 엽서 크기, 108장)
- 아이패드 6세대 + 애플펜슬 1세대
- Windows 노트북 (인터넷 연결 필요: Gemini)
- 세 기기가 함께 쓸 와이파이 (현장 와이파이가 불안하면 휴대용 공유기)

### 1. 프린터 연결 (한 번만)
1. CP1300 을 노트북과 **같은 와이파이**에 연결한다. (프린터 메뉴 → Wi-Fi 설정)
2. 캐논 홈페이지에서 **SELPHY CP1300 Windows 프린터 드라이버**를 받아 설치한다.
3. Windows `설정 → Bluetooth 및 장치 → 프린터 및 스캐너`에서 CP1300 이 보이는지 확인한다.
4. CP1300 → `인쇄 기본 설정`에서
   - 용지 크기: **엽서(Postcard) 100×148mm** (4×6)
   - **테두리 없음** 선택
5. 아무 사진이나 한 장 인쇄해서 프린터가 잘 되는지 확인한다.

### 2. 프로그램 설치 (한 번만)
1. https://www.python.org 에서 Python 3 를 설치한다. 설치 첫 화면에서 **Add python.exe to PATH** 를 꼭 체크.
2. 이 저장소를 내려받는다. (GitHub → Code → Download ZIP → 압축 풀기, 또는 `git clone`)
3. 그 폴더에서 PowerShell 을 열고 실행한다.
```bash
pip install -r requirements.txt
```
4. `.env.example` 을 복사해 `.env` 로 이름을 바꾸고 채운다.
   - `GEMINI_API_KEY=` Google AI Studio 에서 발급한 키
   - `PRINTER_NAME=` 프린터 및 스캐너에 보이는 이름 그대로 (비우면 Windows 기본 프린터)
   - `PRINT=off` 로 두면 인쇄 없이 `prints` 폴더에 저장만 한다. 인화지 아끼며 테스트할 때.

### 3. 실행
`start.bat` 을 더블클릭한다. (또는 PowerShell 에서 `python server.py`)
창에 이렇게 뜬다.
```
 아이패드에서 열 주소 :  http://192.168.0.12:8000/pen
 AI 인식 : 켜짐 (gemini-2.5-flash)
 인쇄    : 켜짐 → Canon SELPHY CP1300
```
처음 실행할 때 Windows 방화벽 창이 뜨면 **개인 네트워크 허용**을 누른다.
아이패드가 접속하지 못하면 노트북 와이파이의 네트워크 프로필이 **개인**인지 확인한다.

### 4. 아이패드
1. 사파리에서 위 주소(`http://…:8000/pen`)를 연다.
2. 공유 버튼 → **홈 화면에 추가** → 홈 화면 아이콘으로 열면 주소창 없이 전체 화면.
3. `설정 → 손쉬운 사용 → 사용법 유도 접근`을 켜고, 앱에서 홈 버튼을 세 번 눌러 시작하면 관객이 다른 앱으로 나갈 수 없다.
4. `설정 → 디스플레이 및 밝기 → 자동 잠금: 안 함`.

작성 화면은 **애플펜슬로 쓴 선만** 받는다. (손바닥이 닿아도 선이 생기지 않음)
손가락으로도 쓰게 하려면 주소 끝에 `?touch=1` 을 붙인다.

### 5. 확인 · 운영
- 6가지 감정(위로·쉼·설렘·용기·그리움·영감)이 나오는 키워드를 하나씩 써 보고, 대사와 장면이 맞게 나오는지 확인.
- 낙서·빈 화면을 송신하면 "텍스트를 인식하지 못했어요" 가 뜨고 인쇄되지 않는지 확인.
- 인쇄 상태: 노트북 브라우저에서 http://localhost:8000/api/printer
- 출력한 기록지 이미지는 `prints/`, 송신 기록(키워드·감정·대사)은 `data/signals.jsonl` 에 쌓인다.
- 노트북 절전 끄기, 인화지·잉크 108장마다 교체.

### 기록지 미리보기
인쇄 없이 6가지 대사의 기록지를 `prints/` 에 만들어 본다.
```bash
python -m kiosk.card
```

---

## 데이터 바꾸기
- 대사 · 장면: `kiosk/film.json` (감정마다 대사를 여러 개 넣으면 그중에서 무작위)
- 장면 이미지: `assets/stills/` (기록지에는 흑백으로 인쇄)
- 기록지 디자인: `kiosk/card.py` (4×6 인치, 300dpi = 1200×1800)
- 작성 화면: `kiosk/pen.html`

## 스푸트니크 아이패드 키오스크 (GitHub Pages)
주소: https://motionseo.github.io/laika-signal/sputnik/
- 6세대 아이패드 **가로 화면** 기준. Safari로 열고 공유 → '홈 화면에 추가'를 하면 주소창 없이 전체 화면으로 열린다.
- 처음 AI를 쓸 때 Gemini API 키를 한 번 물어본다. 키는 그 아이패드 브라우저에만 저장된다. 다시 넣으려면 주소 끝에 `#key` 를 붙여 연다.
- 상영작 · 대사 · 포스터: `sputnik/films.json`, 이미지는 `sputnik/stills/`
- 기록지 저장을 누르면 아이패드 공유 시트가 열린다 → '프린트'로 AirPrint(SELPHY CP1300) 출력, 또는 '이미지 저장'.
- 기록지 번호와 스탬프는 그 아이패드의 브라우저 저장소에만 쌓인다 (방문 기록을 지우면 사라짐).
- `sputnik/standalone.js` 가 claude.ai 버전의 데이터 · AI · 저장 기능을 대신한다.

## 3D 웹 프로토타입 (발표 · 시연용)
`server.py` 를 실행하고 http://localhost:8000 을 열면 기존 3D 송신기 프로토타입이 열린다.
- 송신기 클릭 / Space: 카메라로 카드 인식 후 송신 · C: 카메라 · T: 직접 입력 · Esc: 기록지 치우기
- GitHub Pages 주소(https://motionseo.github.io/laika-signal/)에서는 K 로 Gemini 키를 이 브라우저에만 저장해 쓸 수 있다.

## 글꼴
Pretendard · Anton · Bebas Neue · Courier Prime · Song Myung · Do Hyeon (모두 SIL Open Font License 1.1, `kiosk/fonts/FONTS.md`)
