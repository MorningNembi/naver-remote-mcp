from __future__ import annotations

import time
from typing import Any

import httpx
from pydantic import AnyHttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from fastmcp.server.auth import TokenVerifier
from fastmcp.server.auth.auth import AccessToken
from fastmcp.server.auth.oauth_proxy import OAuthProxy
from fastmcp.utilities.auth import parse_scopes
from fastmcp.utilities.logging import get_logger
from fastmcp.utilities.types import NotSet, NotSetT
import logging

logger = get_logger(__name__)

class NaverProviderSettings(BaseSettings):
    """Settings for Naver OAuth provider."""

    model_config = SettingsConfigDict(
        env_prefix="FASTMCP_SERVER_AUTH_NAVER_",
        env_file=".env",
        extra="ignore",
    )

    client_id: str | None = None
    client_secret: SecretStr | None = None
    base_url: AnyHttpUrl | str | None = None
    redirect_path: str | None = None
    required_scopes: list[str] | None = None
    timeout_seconds: int | None = None
    allowed_client_redirect_uris: list[str] | None = None

    @field_validator("required_scopes", mode="before")
    @classmethod
    def _parse_scopes(cls, v):
        return parse_scopes(v)


class NaverTokenVerifier(TokenVerifier):
    """Token verifier for Naver OAuth tokens.

    네이버의 사용자 프로필 API를 호출하여 검증해야 합니다. 
    이 검증기는 네이버 API 사양에 따라 토큰 검증과 사용자 정보 추출을 처리합니다.
    
    주요 특징:
    - 네이버 프로필 API (/v1/nid/me)를 사용한 토큰 검증
    - resultcode/message 구조를 가진 네이버 특유의 응답 형식 처리
    - 네이버에서 제공하는 포괄적인 사용자 프로필 데이터 추출
    """

    def __init__(
        self,
        *,
        required_scopes: list[str] | None = None,
        timeout_seconds: int = 10,
    ):
        """네이버 토큰 검증기를 초기화합니다.

        Args:
            required_scopes: 필수 OAuth 스코프. 네이버는 최소한 'openid'가 필요합니다.
            timeout_seconds: API 호출을 위한 HTTP 요청 타임아웃 (기본값: 10초)
        """
        super().__init__(required_scopes=required_scopes)
        self.timeout_seconds = timeout_seconds

    async def verify_token(self, token: str) -> AccessToken | None:
        """네이버 OAuth 토큰을 검증하고 사용자 정보를 추출합니다.
        
        이 메서드는 네이버 프로필 API를 호출하여 토큰을 검증하고,
        성공할 경우 사용자 클레임이 포함된 AccessToken을 반환합니다.
        
        Args:
            token: 검증할 액세스 토큰
            
        Returns:
            유효한 경우 사용자 클레임이 포함된 AccessToken, 무효한 경우 None
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            # 네이버 프로필 API 호출
                response = await client.get(
                    "https://openapi.naver.com/v1/nid/me",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "User-Agent": "FastMCP-Naver-OAuth/1.0",
                    },
                )

                # HTTP 상태 코드 확인
                if response.status_code != 200:
                    logger.debug(
                        "Naver profile API returned HTTP %d for token verification",
                        response.status_code,
                    )
                    return None

                # JSON 응답 파싱
                try:
                    api_response = response.json()
                except Exception as e:
                    logger.debug("Failed to parse Naver API response as JSON: %s", e)
                    return None

                # 네이버 프로필 API 결과 코드 확인
                result_code = api_response.get("resultcode")
                if result_code != "00":
                    logger.debug(
                        "Naver API returned error code %s: %s",
                        result_code,
                        api_response.get("message", "Unknown error"),
                    )
                    return None

                # 'response' 필드에서 사용자 프로필 데이터 추출
                user_profile = api_response.get("response")
                if not user_profile or not isinstance(user_profile, dict):
                    logger.debug("Naver API response missing user profile data")
                    return None

                # 필수 사용자 ID 검증
                user_id = user_profile.get("id")
                if not user_id:
                    logger.debug("Naver user profile missing required 'id' field")
                    return None

                # 스코프 검증
                # 네이버의 프로필 API는 스코프 정보를 반환하지 않음
                # 프로필 API 접근 성공으로 스코프 유효성을 간접 검증
                print("required_scopes:",self.required_scopes)
                validated_scopes = self.required_scopes or ["openid"]
                
                if self.required_scopes:
                    if "openid" in self.required_scopes:
                        logger.debug("Naver openid scope validated via successful profile access")
                    else:
                        logger.warning(
                            "Naver scope validation limited - profile API doesn't return scope info"
                        )

                # 네이버 프로필 데이터로부터 사용자 클레임 구성
                user_claims = {
                    "sub": user_id,
                    "iss": "naver",
                }

                # 네이버에서 제공하는 사용자 프로필 필드들
                profile_fields = {
                    "email": user_profile.get("email"),
                    "name": user_profile.get("name"), 
                    "nickname": user_profile.get("nickname"),
                    "profile_image": user_profile.get("profile_image"),
                    "age": user_profile.get("age"),
                    "gender": user_profile.get("gender"),
                    "birthday": user_profile.get("birthday"),
                    "birthyear": user_profile.get("birthyear"),
                    "mobile": user_profile.get("mobile"),
                }

                # 값이 있는 필드만 클레임에 추가
                for field, value in profile_fields.items():
                    if value is not None and value != "":
                        user_claims[field] = value

                # 원본 프로필 데이터 보존
                user_claims["naver_profile"] = user_profile

                # AccessToken 생성
                # Note: 네이버는 프로필 API에서 토큰 만료 정보를 제공하지 않음
                # 토큰 교환 시점에서 expires_in 정보를 별도로 추적해야 함
                access_token = AccessToken(
                    token=token,
                    client_id="naver-verified",  # 네이버 검증된 토큰 식별자
                    scopes=validated_scopes,
                    expires_at=None,  # 토큰 교환 시 설정됨
                    claims=user_claims,
                )

                logger.debug(
                    "Naver token verified successfully for user %s (nickname: %s)", 
                    user_id,
                    user_profile.get("nickname", "unknown")
                )
                return access_token

        except httpx.TimeoutException:
            logger.debug(
                "Naver token verification timed out after %d seconds", 
                self.timeout_seconds
            )
            return None
        except httpx.RequestError as e:
            logger.debug("Network error during Naver token verification: %s", e)
            return None
        except Exception as e:
            logger.error(
                "Unexpected error during Naver token verification: %s", 
                e, 
                exc_info=True
            )
            return None


class NaverProvider(OAuthProxy):
    """FastMCP용 네이버 OAuth 프로바이더.

    이 프로바이더는 모든 FastMCP 서버에 네이버 OAuth 보호 기능을
    쉽게 추가할 수 있게 합니다. 네이버 OAuth 앱 자격 증명과 기본 URL만
    제공하면 바로 사용할 수 있습니다.

    주요 기능:
    - 네이버에 대한 OAuth Proxy
    - 네이버 사용자 정보 API를 통한 자동 토큰 검증
    - 네이버 프로필 API로부터 사용자 정보 추출
    - PKCE, DCR 인터페이스, 메타데이터 제공 등 네이버 로그인이 MCP 표준을 간접적으로 준수하도록 기능 제공

    사용 예시:
        ```python
        from fastmcp import FastMCP
        from fastmcp.server.auth.providers.naver import NaverProvider

        auth = NaverProvider(
            client_id="your_naver_client_id",
            client_secret="your_naver_client_secret",
            base_url="https://my-server.com"
        )

        mcp = FastMCP("My App", auth=auth)
        ```
    """

    def __init__(
        self,
        *,
        client_id: str | NotSetT = NotSet,
        client_secret: str | NotSetT = NotSet,
        base_url: AnyHttpUrl | str | NotSetT = NotSet,
        redirect_path: str | NotSetT = NotSet,
        required_scopes: list[str] | NotSetT = NotSet,
        timeout_seconds: int | NotSetT = NotSet,
        allowed_client_redirect_uris: list[str] | NotSetT = NotSet,
        forward_pkce: bool = True,
    ):
        """네이버 OAuth 프로바이더를 초기화합니다.

        Args:
            client_id: 네이버 개발자센터에서 발급받은 OAuth 클라이언트 ID.
            client_secret: 네이버 개발자센터에서 발급받은 OAuth 클라이언트 시크릿.
            base_url: FastMCP 서버의 공개 URL (OAuth 콜백용).
            redirect_path: OAuth 리다이렉트 경로 (기본값: "/auth/callback").
            required_scopes: 필수 네이버 스코프 (기본값: ["openid"]).
            timeout_seconds: 네이버 API 호출 타임아웃 (기본값: 10초).
            allowed_client_redirect_uris: MCP 클라이언트용 허용된 리다이렉트 URI 패턴.
                None인 경우 모든 URI 허용, 빈 목록인 경우 URI 허용 안함.
            forward_pkce: PKCE 전달 여부 (기본값: True). 네이버 OIDC API는 PKCE를 지원합니다.
        """

        settings = NaverProviderSettings.model_validate(
            {
                k: v
                for k, v in {
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "base_url": base_url,
                    "redirect_path": redirect_path,
                    "required_scopes": required_scopes,
                    "timeout_seconds": timeout_seconds,
                    "allowed_client_redirect_uris": allowed_client_redirect_uris,
                }.items()
                if v is not NotSet
            }
        )

        # 필수 설정 검증
        if not settings.client_id:
            raise ValueError(
                "client_id is required - set via parameter or FASTMCP_SERVER_AUTH_NAVER_CLIENT_ID"
            )
        if not settings.client_secret:
            raise ValueError(
                "client_secret is required - set via parameter or FASTMCP_SERVER_AUTH_NAVER_CLIENT_SECRET"
            )

        # 기본값 적용
        redirect_path_final = settings.redirect_path or "/auth/callback"
        timeout_seconds_final = settings.timeout_seconds or 10
        required_scopes_final = settings.required_scopes or []

        allowed_client_redirect_uris_final = settings.allowed_client_redirect_uris

        # 네이버 토큰 검증기 생성
        token_verifier = NaverTokenVerifier(
            required_scopes=required_scopes_final,
            timeout_seconds=timeout_seconds_final,
        )

        # SecretStr에서 문자열 추출
        client_secret_str = (
            settings.client_secret.get_secret_value() if settings.client_secret else ""
        )
        
        # 네이버 엔드포인트로 OAuth Proxy 초기화
        super().__init__(
            upstream_authorization_endpoint="https://nid.naver.com/oauth2/authorize",
            upstream_token_endpoint="https://nid.naver.com/oauth2/token",
            upstream_client_id=settings.client_id,
            upstream_client_secret=client_secret_str,
            token_verifier=token_verifier,
            base_url=settings.base_url,
            redirect_path=redirect_path_final,
            issuer_url=settings.base_url,  # We act as the issuer for client registration
            allowed_client_redirect_uris=allowed_client_redirect_uris_final,
            forward_pkce=forward_pkce,  # Enable PKCE forwarding to Naver
            token_endpoint_auth_method="client_secret_post",
        )

        logger.info(
            "Initialized Naver OAuth provider for client %s with scopes: %s (PKCE: %s)",
            settings.client_id,
            required_scopes_final,
            "enabled" if forward_pkce else "disabled",
        )