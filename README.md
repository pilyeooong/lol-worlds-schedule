# LOL Worlds 2025 Schedule Scraper

네이버 e스포츠 API를 통해 2025 LOL World Championship 일정 및 결과를 수집합니다.

## 주요 기능

- ✅ 네이버 e스포츠 API에서 월별 경기 데이터 수집
- ✅ 팀 정보, 점수, 로고, 경기장 등 상세 정보 포함
- ✅ UTC → KST 시간대 자동 변환
- ✅ 과거 경기/예정 경기 자동 분류
- ✅ 빠르고 안정적인 API 기반 데이터 수집

## 설치

```bash
pip install requests
```

## 사용법

### 기본 사용 (10월, 11월 데이터 수집)
```bash
python main.py --year 2025 --out lol_worlds_2025.json
```

### 특정 월만 수집
```bash
python main.py --year 2025 --months "10" --out lol_worlds_oct.json
python main.py --year 2025 --months "11" --out lol_worlds_nov.json
```

### 여러 월 수집
```bash
python main.py --year 2025 --months "10,11,12" --out lol_worlds.json
```

### 표준 출력으로 결과 확인
```bash
python main.py --year 2025 --months "10"
```

## 출력 형식

```json
{
  "tournament": "LOL Worlds",
  "year": 2025,
  "updated_at": "2025-11-03T17:35:16.971960+09:00",
  "source": {
    "name": "Naver Esports API",
    "url": "https://esports-api.game.naver.com/service/v2/schedule/month"
  },
  "counts": {
    "total": 41,
    "past": 40,
    "upcoming": 1
  },
  "past_matches": [...],
  "upcoming_matches": [...],
  "all_matches": [...]
}
```

### 경기 데이터 구조

```json
{
  "datetime_utc": "2025-11-09T07:00:00+00:00",
  "datetime_kst": "2025-11-09T16:00:00+09:00",
  "overview_page": "LOL Worlds",
  "phase": "결승전",
  "round": "결승전",
  "best_of": 5,
  "teams": {
    "team1": {
      "name": "kt 롤스터",
      "logo": "https://nng-phinf.pstatic.net/..."
    },
    "team2": {
      "name": "T1",
      "logo": "https://nng-phinf.pstatic.net/..."
    }
  },
  "score": {
    "team1": 0,
    "team2": 0
  },
  "winner": null,
  "status": "BEFORE",
  "venue": "중국 청두 동안호 Sports Park",
  "vod": null,
  "finished": false
}
```

## 2025 LOL Worlds 통계

- **총 경기**: 41경기
- **종료**: 40경기
- **예정**: 1경기 (결승전: kt 롤스터 vs T1, 11/9 16:00 KST)

### 라운드별 경기 수
- 플레이인: 1경기
- 스위스 1R: 8경기
- 스위스 2R: 8경기
- 스위스 3R: 8경기
- 스위스 4R: 6경기
- 스위스 5R: 3경기
- 8강: 4경기
- 4강: 2경기
- 결승전: 1경기

## API 정보

- **엔드포인트**: `https://esports-api.game.naver.com/service/v2/schedule/month`
- **파라미터**:
  - `month`: YYYY-MM 형식 (예: 2025-10)
  - `topLeagueId`: world_championship
  - `relay`: false

## 의존성

- Python 3.9+
- requests 2.32.5+

## 변경 이력

### v2.0.0 (2025-11-03)
- ✅ Playwright 웹 스크래핑에서 **네이버 e스포츠 API 직접 호출**로 전환
- ✅ 속도 및 안정성 대폭 개선 (브라우저 자동화 의존성 제거)
- ✅ **전체 41개 경기 수집 완료** (10월 38경기 + 11월 3경기)
- ✅ 팀 로고 URL 완전 지원
- ✅ 경기 상태 분류 정확도 개선

### v1.0.0 (Initial - Playwright 기반)
- ❌ Playwright 기반 웹 스크래핑 (window.__NEXT_DATA__)
- ❌ 제한된 데이터 수집 (3개 경기만 수집됨)
- ❌ 브라우저 자동화 의존성 필요

### v0.x (Leaguepedia API)
- Leaguepedia Cargo API 기반 구현
- Rate limit 이슈로 인한 불안정성
- 데이터 지연 및 불완전한 정보

## 라이선스

MIT
