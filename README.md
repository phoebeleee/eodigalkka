# 어디갈까

국내 여행지를 고를 때 지역과 장소 종류로 검색하고, 장소마다 주소와 한 문장 추천 이유를 확인할 수 있는 웹 서비스입니다.

[서비스 열기](https://eodigalkka-ten.vercel.app/) · [기획서](기획서.md) · [제작 검증 기록](제작검증기록.md)

## 사용 방법

1. 약도나 목록에서 지역을 고르고 장소 종류를 선택합니다.
2. 간결한 안내체 또는 친근한 여행 가이드체와 정렬 기준을 선택합니다.
3. **여행지 찾기**를 눌러 최대 10곳의 이름, 주소, 추천 이유를 확인합니다.

추천 이유를 불러오지 못해도 장소 이름과 주소는 볼 수 있습니다.

- 기본 정렬인 **방문자순**은 관광지식정보시스템의 [2025년 주요관광지점 입장객통계 지역별 상위지점 목록](https://know.tour.go.kr/stat/tourReportBizDis.do)에서 지원 지역 6곳의 상위 10개 지점씩을 사용합니다. TourAPI 후보와 지역·시군구·장소명이 일치할 때만 입장객 수를 연결합니다. 연간 합계나 분기를 선택할 수 있고, 미집계 월이 포함된 분기와 연결된 지점이 없는 곳은 집계 없음으로 표시합니다.
- **정확도순**은 최근 수정된 후보 최대 60곳에서 장소 종류와 지역 주소의 일치, 번지나 건물 번호 기재 여부를 우선합니다. 같은 조건이면 TourAPI의 수정일순을 따릅니다. **정보 업데이트순**은 TourAPI가 제공하는 수정일순으로 보여 줍니다.

## 데이터와 모델

- 장소 정보는 한국관광공사 [국문 관광정보 서비스](https://www.data.go.kr/data/15101578/openapi.do)에서 가져옵니다.
- 추천 이유는 [Gemini 3.5 Flash-Lite](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite) (`gemini-3.5-flash-lite`)로 생성합니다. 서버가 목록의 공개 장소 정보만 한 요청에 넣고, 장소 ID를 기준으로 결과를 연결합니다.
- 브라우저는 같은 주소의 `/api/places`를 호출합니다. FastAPI 서버가 두 외부 API를 호출하며, 프롬프트는 [`prompts/reason.txt`](prompts/reason.txt)에 있습니다.

## 환경변수

| 이름 | 용도 |
|---|---|
| `TOUR_API_KEY` | 한국관광공사 TourAPI 서비스 인증 |
| `GEMINI_API_KEY` | Gemini Developer API 인증 |

Vercel의 **Settings → Environment Variables**에서 두 값을 Production의 Secret으로 등록하고 다시 배포합니다.

## 로컬 실행

작업 폴더에서 가상환경을 만듭니다. 검색까지 실행하려면 위 환경변수를 PowerShell 세션에 설정합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app
```

브라우저에서 [첫 화면](http://127.0.0.1:8000/)과 [서버 상태](http://127.0.0.1:8000/api/ping)를 확인할 수 있습니다.
