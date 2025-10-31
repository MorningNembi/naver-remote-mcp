# (3부) MCP 실전 쿡북: OAuth 인증이 통합된 MCP 서버 구축하기

본 프로젝트는 FastMCP에서 제공하는 인증 시스템을 활용하여, 네이버 로그인(OAuth 2.0) 및 캘린더 연동 기능이 통합된 MCP 서버를 구축하는 예제입니다.

복잡한 OAuth 인증 과정과 토큰 관리를 서버가 대신 처리하도록 자동화함으로써, 사용자는 한 번의 로그인만으로 캘린더 등록과 같은 개인화된 AI 어시스턴트 기능을 편리하게 사용할 수 있습니다.

<br>

## 🚀 MCP 실전 쿡북 4부작 시리즈

✔︎ [(1부) MCP 실전 쿡북: LangChain에서 네이버 검색 도구 연결하기](https://wiki.navercorp.com/x/_lt1-/)

✔︎ [(2부) MCP 실전 쿡북: 세션 관리와 컨텍스트 유지 전략](https://wiki.navercorp.com/x/AVx1-/) 

✔︎ [(3부) MCP 실전 쿡북: OAuth 인증이 통합된 MCP 서버 구축하기](https://wiki.navercorp.com/x/DFx1-/) **(본 프로젝트)**

✔︎ [(4부) 운영과 확장을 위한 다양한 팁](https://wiki.navercorp.com/x/Glx1-/)

<br>

## ⚙️ 1. 사전 준비 사항

본격적인 실습에 앞서, 외부 API 및 서비스 연동을 위한 몇 가지 설정이 필요합니다.

### 1.1. Ngrok 설치 및 등록 (선택 사항)

본 예제는 로컬 환경에서 서버를 실행하므로, 네이버 개발자 센터의 콜백 URL이 접근할 수 있도록 터널링 도구인 **Ngrok**을 사용합니다. 실제 운영 중인 도메인이 있다면 이 단계는 건너뛰고 해당 도메인을 사용해도 됩니다.

1.  [Ngrok 공식 사이트](https://ngrok.com/)에서 회원가입 후, 인증 토큰을 등록합니다.
2.  터미널에서 아래 명령어를 실행하여 로컬 8000 포트를 공개 URL로 매핑합니다.
    ```bash
    ngrok http 8000
    ```
3.  발급된 공개 URL (ex: `https://xxx.ngrok-free.app`)을 확인하고, `4. 환경 변수 설정`의 `BASE_URL` 값으로 사용합니다.

### 1.2. 네이버 개발자 센터 설정

네이버의 API 및 OAuth 기능을 사용하기 위해 애플리케이션을 등록하고 설정해야 합니다.

1.  [네이버 개발자 센터](https://developers.naver.com/main/) \> **Application 등록**
2.  **애플리케이션 이름**을 설정합니다.
3.  **사용 API**에서 '검색', '네이버 로그인', '캘린더'를 찾아 추가합니다.
4.  **로그인 오픈 API 서비스 환경**에서 'PC 웹' 환경을 선택합니다.
      - **서비스 URL**: MCP 서버의 엔드포인트 주소를 입력합니다. (ex: `https://xxx.ngrok-free.app`)
      - **네이버 로그인 Callback URL**: 서버 주소 뒤에 `/auth/callback`을 추가합니다. (ex: `https://xxx.ngrok-free.app/auth/callback`)
5.  **비로그인 오픈 API 서비스 환경**에서
      - **서비스 URL**: MCP 서버의 엔드포인트 주소를 입력합니다. (ex: `https://xxx.ngrok-free.app`)
6.  페이지 하단의 **[수정]** 버튼을 클릭해 설정을 완료합니다.
7.  **멤버 관리** 탭에서 테스트할 네이버 ID를 등록합니다. (애플리케이션이 '개발 중' 상태일 경우, 여기에 등록된 ID만 로그인이 가능합니다.)

<br>

## 🛠️ 2. 프로젝트 설정

### 2.1. 프로젝트 구성

```
mcp_cookbook_part3/
├── remote_auth_server.py    # FastMCP 서버 (네이버 OAuth)
├── fastmcp_client.py        # LangGraph 기반 클라이언트
├── naver.py                 # 네이버 OAuth Provider 커스텀 구현
├── requirements.txt         # 파이썬 패키지 목록
└── .env                     # 환경 변수 파일
```

### 2.2. 패키지 설치

본 프로젝트는 Python 3.11 이상, 3.13 미만 환경을 권장합니다.

1.  루트 디렉토리에 `requirements.txt` 파일을 생성하고 아래 내용을 추가합니다.

    **requirements.txt**

    ```txt
    fastmcp==2.12.5
    mcp==1.16.0
    langchain-naver==0.1.1
    langchain==0.3.27
    langgraph==0.6.7
    python-dotenv==1.1.1
    pytz==2025.2
    ```

2.  가상환경을 생성하고 패키지를 설치합니다.

    ```bash
    # 1. 파이썬 가상환경 생성
    python -m venv .venv

    # 2. 가상환경 활성화 (macOS/Linux)
    source .venv/bin/activate
    #    (Windows)
    #    .\.venv\Scripts\activate.ps1

    # 3. 패키지 설치
    pip install -r requirements.txt
    ```

### 2.3. 환경 변수 설정

루트 디렉토리에 `.env` 파일을 생성하고, [사전 준비 사항]에서 발급받은 키와 URL을 입력합니다.

  - `CLOVA_STUDIO_API_KEY`: [CLOVA Studio](https://clovastudio.ncloud.com/)에서 발급받은 API Key
  - `NAVER_CLIENT_ID`: 네이버 개발자 센터의 Client ID
  - `NAVER_CLIENT_SECRET`: 네이버 개발자 센터의 Client Secret
  - `BASE_URL`: Ngrok 또는 운영 중인 도메인 주소 (ex: `https://xxx.ngrok-free.app`)

**.env**

```env
CLOVA_STUDIO_API_KEY=YOUR_API_KEY
NAVER_CLIENT_ID=YOUR_CLIENT_ID
NAVER_CLIENT_SECRET=YOUR_CLIENT_SECRET
BASE_URL=https://xxx.ngrok-free.app
```

<br>

## 🏃 3. 실행 방법

실행을 위해 총 3개의 터미널이 필요합니다. (Ngrok, 서버, 클라이언트)

1.  **(터미널 1)** **Ngrok 실행**

    ```bash
    # 1. 사전 준비 사항에서 설정한 포트로 실행
    ngrok http 8000
    ```

2.  **(터미널 2)** **인증 MCP 서버 실행**

    ```bash
    # 2. 가상환경 활성화
    source .venv/bin/activate

    # 3. 인증 서버 실행
    python remote_auth_server.py
    ```

3.  **(터미널 3)** **FastMCP 클라이언트 실행**

    ```bash
    # 4. 가상환경 활성화
    source .venv/bin/activate

    # 5. 클라이언트 실행
    python fastmcp_client.py
    ```

클라이언트가 실행되면 MCP 표준에 따라 **자동으로 브라우저가 열리며 네이버 로그인 페이지로 이동**합니다. 로그인 및 권한 동의를 완료하면 인증 토큰이 로컬에 캐시되고, 터미널에서 AI 어시스턴트와 대화를 시작할 수 있습니다.

<br>

## 🔑 4. 핵심 구현 내용: OAuth Proxy

본 프로젝트의 핵심은 `naver.py` 파일입니다.

FastMCP는 `OAuthProxy`라는 강력한 기능을 제공하여, 네이버/구글처럼 MCP 표준(DCR 등)을 지원하지 않는 외부 IdP를 MCP 표준을 준수하는 것처럼 '번역'해줍니다.

`naver.py`는 FastMCP의 `GoogleProvider`를 기반으로, **네이버 API 명세에 맞게** 다음과 같은 부분을 커스터마이징한 예시입니다.

1.  **토큰 검증 방식**: 네이버의 `/v1/nid/me` (사용자 프로필) API를 호출하여 토큰의 유효성을 검증하도록 `NaverTokenVerifier`를 구현했습니다.
2.  **API 엔드포인트**: 네이버의 공식 인증/토큰 URL(`https://nid.naver.com/...`)을 사용하도록 `NaverProvider`를 설정했습니다.
3.  **인증 방식**: 네이버가 요구하는 `client_secret_post` 인증 방식을 명시적으로 지정했습니다.

이 구조를 참고하면 네이버뿐만 아니라 \*\*다른 소셜 로그인이나 기업용 SSO(Single Sign-On)\*\*도 쉽게 MCP 서버에 통합할 수 있습니다.

-----