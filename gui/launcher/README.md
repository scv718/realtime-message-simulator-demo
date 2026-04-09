# Launcher Scaffold

이 디렉터리는 새 공개용 GUI 런처를 다시 작성하기 위한 자리다.

현재 단계에서 유지할 기준:

- 서버 계약은 `object-feed`, `event-feed`만 사용한다.
- 레거시 `kamd`, `mcrc` 상태명과 API 경로는 가져오지 않는다.
- 기존 참조본에서는 레이아웃, 패키징 흐름, 프로세스 실행 유틸만 참고한다.

우선 이관 후보:

- 프로세스 실행/종료 관리
- 패키징 엔트리 포인트
- 공통 입력 위젯
- 지도 캔버스의 일반 표시 로직

새로 작성할 영역:

- 메인 컨트롤러
- 서버 요청 클라이언트
- 피드별 폼 정의
- 로그 분류 규칙
- payload 바인딩 규칙

현재 포함된 스캐폴드:

- [client.py](/mnt/d/private/saws-sim/realtime-message-simulator-demo/gui/launcher/client.py)
  - `object-feed`, `event-feed`용 REST/SSE 범용 클라이언트
  - 레거시 폴백 없음

- [app.py](/mnt/d/private/saws-sim/realtime-message-simulator-demo/gui/launcher/app.py)
  - `tkinter` 기반 최소 런처
  - server/mock 전환
  - server/mock 프로세스 시작/종료
  - start/stop/history/stream/inspect 호출
  - 런타임 상태 표시
  - 히스토리 테이블, 상세 JSON, 지도형/이벤트형 시각 패널 포함

- [package.py](/mnt/d/private/saws-sim/realtime-message-simulator-demo/gui/launcher/package.py)
  - server JAR 빌드
  - launcher/mock/docs/runtime 묶음 zip 생성
