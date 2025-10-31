# Naver Remote MCP

네이버 OAuth 인증을 통해 네이버 검색 및 네이버 캘린더 일정 추가 기능이 통합된 MCP 서버입니다.  
MCP 서버를 연결하면 자동으로 네이버 로그인 페이지로 리다이렉트 됩니다. 로그인과 권한 부여를 통해 에이전트에서 네이버 웹 검색과 개인화 된 네이버 캘린더 일정 추가를 진행할 수 있습니다.

<img width="800" height="700" alt="image" src="https://github.com/user-attachments/assets/5e38b6ae-78a9-4556-8678-9c2086912f7d" />

## 🎯 Tool List

- `get_current_time`: 현재 시간을 반환하는 도구입니다. 한국 시간(KST, UTC+9) 기준으로 현재 날짜와 시간을 제공합니다.
- `web_search`: 네이버 웹 검색을 수행하는 도구입니다.
- `create_calendar_schedule`: 네이버 캘린더에 새로운 일정을 추가하는 도구입니다.

## 🛠️ 기술 스택

- FastMCP, Starlette, httpx
- 네이버 OAuth 2.0
- CLOVA Studio API

## 📦 설치

```bash
# 의존성 설치
pip install requirements.txt

# .env 파일 생성
NAVER_CLIENT_ID=your_client_id
NAVER_CLIENT_SECRET=your_client_secret
BASE_URL=https://your-ngrok-url
CLOVA_STUDIO_API_KEY=your_clova_studio_api_key
```

## 🚀 실행
**FastMCP 서버 실행**
```bash
python remote_auth_server.py
```
**FastMCP 클라이언트 실행**
```bash
python fastmcp_client.py
```

ngrok 설정 (동시에 다른 터미널에서):
```bash
ngrok http 8000
```

## 📋 네이버 Developers 설정

### 1. 앱 생성 및 기본 설정

- https://developers.naver.com/ 접속
- Application 등록 → 애플리케이션 이름 설정
- 사용 API에서 '검색', '네이버 로그인', '캘린더' 추가
- 로그인 오픈 API 서비스 환경에서 'PC 웹' 선택
- 발급된 Client ID를 NAVER_CLIENT_ID로 저장

### 2. 네이버 로그인 설정

- 로그인 오픈 API 서비스 환경 > 서비스 URL 입력
- 예: https://your-ngrok-url
- 네이버 로그인 Callback URL 등록
- 예: https://your-ngrok-url/auth/callback

### 3. Client Secret 설정

- 애플리케이션 설정에서 Client Secret 확인
- 발급받은 키를 NAVER_CLIENT_SECRET에 저장

### 4. 비로그인 오픈 API 설정

- 비로그인 오픈 API 서비스 환경 > 서비스 URL 입력
- 예: https://your-ngrok-url

### 5. 테스터 등록 (필수)

- 멤버 관리 탭에서 테스트할 네이버 ID 등록
- 애플리케이션이 '개발 중' 상태일 경우, 등록된 ID만 로그인 가능

### 6. (선택) 애플리케이션 공개

- 개발 완료 후 애플리케이션을 공개 상태로 변경 가능


## 💡 사용 방법

### 1. MCP 클라이언트 설정

FastMCP 서버를 실행한 후, Claude Desktop 등 MCP 클라이언트의 설정 파일에 다음 추가:
```json
{
  "mcpServers": {
    "naver-remote-mcp": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "https://your-ngrok-url/mcp"]
    }
  }
}
```


### 2. 기본 흐름

장소 검색 후 캘린더에 일정 추가:
"예술의 전당 주소 검색해주고 내일 오후 3시에 방문일정 추가해줘. 일정에 주소 메모해 줘"

- web_search("예술의 전당 주소") → 장소 정보 검색

- get_current_time() -> 현재 날짜와 시간 반환
- create_calendar_schedule(title="...", description="내용") → 현재 시간을 기반으로 추가하고자 하는 날짜에 일정 추가


## 🏗️ 기술 구조

### naver.py

**NaverTokenVerifier**: 네이버 OAuth 토큰 검증

- 사용자 프로필 API(/v1/nid/me)를 호출하여 토큰 유효성 검증
- 사용자 정보 추출 및 검증

**NaverProvider**: OAuthProxy 상속, 네이버 OAuth 구현

- OIDC API: PKCE (Proof Key for Code Exchange) 지원
- 네이버의 client_secret_post 인증 방식 지원
- 토큰 저장/갱신 관리
- 사용자 정보 추출

### remote_auth_server.py

**MCP 서버** (FastMCP 기반)

- 3개 도구: send_message_to_me, send_message, search_naver_friends

### fastmcp_client.py

**FastMCP OAuth 지원 클라이언트**
- OAuth가 적용된 fastmcp 서버에 호환되는 fastmcp 클라이언트
- 네이버의 HCX-005 모델 활용

---

## ⚙️ 주요 특징
✅ **간편한 OAuth 연동**: 네이버의 표준 OAuth 2.0 구현  
✅ **장문 메시지 지원**: 200자 이상도 링크로 웹 표시  
✅ **반응형 HTML**: 모바일/데스크톱 모두 최적화  
✅ **환경변수 토큰 관리**: 로그인 후 토큰 자동 저장/사용  
✅ **CLOVA Studio 연동**: 네이버의 AI 모델 활용 가능
