# LOL Worlds Schedule Fetcher

Leaguepedia Cargo API를 사용하여 LOL 월드 챔피언십 일정과 결과를 JSON으로 가져오는 Python 스크립트입니다.

## 주요 기능

- ✅ MatchSchedule 테이블에서 경기 일정/결과 조회
- ✅ Teams 테이블과 JOIN하여 팀 로고 이미지 정보 포함
- ✅ UTC → KST 시간대 자동 변환
- ✅ 과거 경기/예정 경기 자동 분류
- ✅ API Rate Limit 대응 (쿼리 사이 1.5초 딜레이)

## 설치 및 환경 설정

### pyenv 가상환경 (권장)

```bash
# 가상환경이 이미 설정되어 있음
cd /Users/heopil-yeong/Documents/lol-worlds-schedule

# Python 버전 확인 (.python-version 파일로 자동 활성화)
python --version  # Python 3.12.6

# 의존성: 표준 라이브러리만 사용 (추가 설치 불필요)
```

## 사용법

### 기본 사용

```bash
# 현재 연도(2025) 데이터 가져오기
python main.py --out lol_worlds_2025.json

# 특정 연도 지정
python main.py --year 2024 --out lol_worlds_2024.json

# STDOUT으로 출력
python main.py --year 2025
```

### 출력 JSON 구조

```json
{
  "tournament": "LOL Worlds",
  "year": 2025,
  "updated_at": "2025-11-02T12:00:00+09:00",
  "source": {
    "name": "Leaguepedia (lol.fandom.com) Cargo API",
    "tables": ["MatchSchedule"],
    "reference": "Module:CargoDeclare/MatchSchedule"
  },
  "counts": {
    "total": 50,
    "past": 30,
    "upcoming": 20
  },
  "past_matches": [...],
  "upcoming_matches": [...],
  "all_matches": [
    {
      "datetime_utc": "2025-09-25T12:00:00+00:00",
      "datetime_kst": "2025-09-25T21:00:00+09:00",
      "overview_page": "2025 Season World Championship/Play-In",
      "phase": "Play-In",
      "round": "Round 1",
      "best_of": 3,
      "teams": {
        "team1": {
          "name": "T1",
          "logo": "T1logo.png"
        },
        "team2": {
          "name": "Gen.G",
          "logo": "Gen.Glogo.png"
        }
      },
      "score": {
        "team1": 2,
        "team2": 1
      },
      "winner": "T1"
    }
  ]
}
```

## API Rate Limit 주의사항

Leaguepedia API는 다음과 같은 제한이 있습니다:

- **쿼리당 결과 제한**: 일반 사용자 500개, 관리자 5,000개
- **권장 딜레이**: 쿼리 사이 1-2초 대기 (스크립트에 1.5초 자동 적용)
- **Rate Limiting**: 과도한 요청 시 일시적 차단 (10-15분 대기 필요)

### Rate Limit 발생 시

```bash
# 에러 메시지
API Error (ratelimited): You've exceeded your rate limit. Please wait some time and try again.

# 해결 방법: 10-15분 대기 후 재시도
sleep 600  # 10분 대기
python main.py --year 2025 --out lol_worlds_2025.json
```

## 테스트

### JOIN 쿼리 테스트

Teams 테이블과의 JOIN이 정상 작동하는지 확인:

```bash
# Rate limit 해제 후 실행
python test_join_query.py
```

예상 출력:
```
=== Success! Found 3 matches ===

=== First Match Keys ===
['MS DateTime UTC', 'MS Team1', 'MS Team2', 'MS Team1Score', 'MS Team2Score', 'MS Winner', 'MS OverviewPage', 'Team1Image', 'Team2Image']

=== First Match Data ===
{
  "MS DateTime UTC": "2025-09-25 12:00:00",
  "MS Team1": "T1",
  "MS Team2": "Gen.G",
  "Team1Image": "T1logo.png",
  "Team2Image": "Gen.Glogo.png",
  ...
}
```

## 기술 세부 사항

### API 쿼리 구조

```python
# 테이블 JOIN
tables = "MatchSchedule=MS, Teams=Team1, Teams=Team2"

# 팀 이름으로 조인
join_on = "MS.Team1=Team1.Name,MS.Team2=Team2.Name"

# 필드 선택 (alias 사용)
fields = [
    "MS.DateTime_UTC",
    "MS.Team1",
    "MS.Team2",
    "Team1.Image=Team1Image",  # Team1의 Image를 Team1Image로 alias
    "Team2.Image=Team2Image",
]
```

### 필드명 매핑

API는 필드명을 공백으로 변환하여 반환합니다:
- `MS.DateTime_UTC` → `"MS DateTime UTC"`
- `MS.Team1` → `"MS Team1"`
- `Team1Image` → `"Team1Image"` (alias는 그대로)

스크립트는 여러 가능한 키 이름을 자동으로 시도합니다.

## 문제 해결

### 1. DateTime 필드가 null인 경우

일부 경기는 시간 정보가 없을 수 있습니다 (TBD 경기).

### 2. 팀 로고가 null인 경우

Teams 테이블에 해당 팀 정보가 없거나 로고가 설정되지 않은 경우입니다.

### 3. JOIN 실패

팀 이름이 MatchSchedule과 Teams 테이블에서 정확히 일치해야 합니다.

## 참고 자료

- [Leaguepedia API Documentation](https://lol.fandom.com/wiki/Help:API_Documentation)
- [MatchSchedule Table Schema](https://lol.fandom.com/wiki/Module:CargoDeclare/MatchSchedule)
- [Teams Table Schema](https://lol.fandom.com/wiki/Module:CargoDeclare/Teams)
- [MediaWiki Cargo API](https://www.mediawiki.org/wiki/Extension:Cargo)

## 라이선스

MIT License

## 변경 이력

### v2.0 (2025-11-02)
- ✅ Teams 테이블 JOIN으로 팀 로고 이미지 지원
- ✅ Rate limit 대응 개선 (1.5초 딜레이)
- ✅ 필드명 매핑 유연성 개선
- ✅ 에러 처리 개선

### v1.0
- ✅ 기본 MatchSchedule 데이터 조회
- ✅ UTC → KST 시간대 변환
- ✅ 과거/예정 경기 분류
