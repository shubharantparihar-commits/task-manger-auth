from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm

from app.database import DbSession
from app.models import User
from app.schemas.auth import Token, UserOut, UserRegister
from app.services.auth import (
    authenticate_user,
    create_access_token,
    get_current_user,
    register_user,
)

router = APIRouter()


@router.post("/register", status_code=201, response_model=UserOut)
def register(data: UserRegister, db: DbSession):
    return register_user(db, data)


@router.post("/token", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    user = authenticate_user(db, form.username, form.password)
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(access_token=create_access_token(user.id), token_type="bearer")


@router.get("/me", response_model=UserOut)
def read_me(current_user: Annotated[User, Depends(get_current_user)]):
    return current_user
