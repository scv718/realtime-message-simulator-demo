# Realtime Message Simulator Demo

실시간 메시지 생성, 전송 제어, 모니터링, 데스크톱 런처 패키징을 일반 목적 도메인으로 다시 구성하기 위한 신규 공개용 레포 골격이다.

이 디렉터리는 기존 `saws-sim` 참조본을 직접 공개하지 않고, 공개 가능한 구조와 명칭으로 다시 시작하는 작업 공간이다.

## Structure

- `server/`
  - Spring Boot 기반 API, generator, monitoring 골격
- `gui/launcher/`
  - Python 데스크톱 런처와 패키징 엔트리 포인트
- `mock-server/`
  - 독립 데모 및 계약 검증용 mock server 자리
- `docs/`
  - 공개용 아키텍처와 API 계약 문서

## Initial Scope

- `object-feed`
  - 위치와 상태가 갱신되는 이동 객체 스트림
- `event-feed`
  - 특정 시점에 발생하는 이벤트 스트림

## First Run Targets

서버:

```bash
cd server
./gradlew bootRun
```

런처:

```bash
python3 gui/launcher/app.py
```

패키징:

```bash
python3 gui/launcher/package.py all
```

예상 엔드포인트:

- `POST /api/object-feed/start`
- `POST /api/object-feed/stop`
- `POST /api/event-feed/start`
- `POST /api/event-feed/stop`
- `GET /api/monitor/object-feed/history`
- `GET /api/monitor/object-feed/stream`
- `GET /api/monitor/event-feed/history`
- `GET /api/monitor/event-feed/stream`

## Notes

- 현재 커밋은 최소 실행 가능한 첫 통합본이다.
- 기존 참조본의 `kamd`, `mcrc`, `track`, `missile`, `airdef` 축은 사용하지 않는다.
- 레거시 호환 API나 폴백 경로는 넣지 않는다.
