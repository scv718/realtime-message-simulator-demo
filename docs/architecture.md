# Architecture Draft

초기 구조는 아래 책임 분리를 기준으로 한다.

- `api`
  - 시작/중지, history, stream 엔드포인트
- `service`
  - 샘플 frame 생성, feed 상태 유지, history 버퍼 관리
- `model`
  - 공개용 DTO와 frame 모델
- `gui/launcher`
  - 로컬 서버 실행, 사용자 입력 수집, 지도/로그 표시
- `mock-server`
  - 독립 계약 검증

이 단계에서는 기존 참조본의 클래스명과 패키지 경계를 이식하지 않는다.
