"""Auth routes: register, login, refresh rotation, logout, current user."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from backend.application.ports import RefreshTokenBlacklistPort, UserRepositoryPort
from backend.application.use_cases.login_user import LoginUser
from backend.application.use_cases.logout_user import LogoutUser
from backend.application.use_cases.refresh_token import RefreshToken
from backend.application.use_cases.register_user import RegisterUser
from backend.core.security import TokenService
from backend.domain.entities import User as DomainUser
from backend.interfaces.deps import (
    get_current_user,
    get_refresh_blacklist,
    get_token_service,
    get_user_repo,
)
from backend.interfaces.rate_limit import limiter, login_rate_limit
from backend.interfaces.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPairResponse,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["auth"])

UserRepoDep = Annotated[UserRepositoryPort, Depends(get_user_repo)]
BlacklistDep = Annotated[RefreshTokenBlacklistPort, Depends(get_refresh_blacklist)]
TokenServiceDep = Annotated[TokenService, Depends(get_token_service)]
CurrentUserDep = Annotated[DomainUser, Depends(get_current_user)]


def get_register_user(user_repo: UserRepoDep) -> RegisterUser:
    return RegisterUser(user_repo=user_repo)


def get_login_user(user_repo: UserRepoDep, token_service: TokenServiceDep) -> LoginUser:
    return LoginUser(user_repo=user_repo, token_service=token_service)


def get_refresh_token_use_case(
    user_repo: UserRepoDep,
    blacklist: BlacklistDep,
    token_service: TokenServiceDep,
) -> RefreshToken:
    return RefreshToken(user_repo=user_repo, blacklist=blacklist, token_service=token_service)


def get_logout_user(blacklist: BlacklistDep, token_service: TokenServiceDep) -> LogoutUser:
    return LogoutUser(blacklist=blacklist, token_service=token_service)


RegisterUserDep = Annotated[RegisterUser, Depends(get_register_user)]
LoginUserDep = Annotated[LoginUser, Depends(get_login_user)]
RefreshTokenDep = Annotated[RefreshToken, Depends(get_refresh_token_use_case)]
LogoutUserDep = Annotated[LogoutUser, Depends(get_logout_user)]


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a user",
)
async def register(payload: RegisterRequest, use_case: RegisterUserDep) -> UserResponse:
    user = await use_case.execute(payload.email, payload.password)
    return UserResponse.model_validate(user)


@router.post("/login", response_model=TokenPairResponse, summary="Log in")
@limiter.limit(login_rate_limit)
async def login(
    request: Request, payload: LoginRequest, use_case: LoginUserDep
) -> TokenPairResponse:
    pair = await use_case.execute(payload.email, payload.password)
    return TokenPairResponse(access_token=pair.access_token, refresh_token=pair.refresh_token)


@router.post("/refresh", response_model=TokenPairResponse, summary="Rotate a refresh token")
async def refresh(payload: RefreshRequest, use_case: RefreshTokenDep) -> TokenPairResponse:
    pair = await use_case.execute(payload.refresh_token)
    return TokenPairResponse(access_token=pair.access_token, refresh_token=pair.refresh_token)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke a refresh token",
)
async def logout(payload: LogoutRequest, use_case: LogoutUserDep) -> Response:
    await use_case.execute(payload.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserResponse, summary="Current user")
async def me(current_user: CurrentUserDep) -> UserResponse:
    return UserResponse.model_validate(current_user)
