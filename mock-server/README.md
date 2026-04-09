# Mock Server Scaffold

새 공개용 GUI와 서버를 독립적으로 검증하기 위한 mock server 자리다.

목표:

- `object-feed`, `event-feed` 기준의 history/stream 응답 제공
- GUI 없이도 계약을 빠르게 확인
- 패키지/전송 로직과 무관한 프런트 개발 지원

이 디렉터리의 mock 구현은 기존 참조본의 레거시 경로를 포함하지 않는다.

현재 구현된 경로:

- `POST /api/object-feed/start`
- `POST /api/object-feed/stop`
- `POST /api/event-feed/start`
- `POST /api/event-feed/stop`
- `POST /api/frame/inspect`
- `GET /api/monitor/object-feed/history`
- `GET /api/monitor/object-feed/stream`
- `GET /api/monitor/event-feed/history`
- `GET /api/monitor/event-feed/stream`
