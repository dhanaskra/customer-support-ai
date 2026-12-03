from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import get_current_user, require_roles
from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.modules.users.service import AuthenticationService

web_router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@web_router.get("/login")
def login_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"error": None},
    )


@web_router.post("/login")
def login(
    request: Request,
    email: Annotated[str, Form()],
    password: Annotated[str, Form()],
    db: Annotated[Session, Depends(get_db)],
):
    authentication_service = AuthenticationService(db)

    try:
        access_token = authentication_service.login(
            email=email,
            password=password,
        )
    except ValueError:
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={"error": "Invalid email or password."},
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    response = RedirectResponse(
        url="/dashboard",
        status_code=status.HTTP_303_SEE_OTHER,
    )

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=settings.APP_ENV.lower() == "production",
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )

    return response


@web_router.post("/logout")
def logout():
    response = RedirectResponse(
        url="/login",
        status_code=status.HTTP_303_SEE_OTHER,
    )

    response.delete_cookie(
        key="access_token",
        path="/",
        httponly=True,
        secure=settings.APP_ENV.lower() == "production",
        samesite="lax",
    )

    return response


@web_router.get("/dashboard")
def dashboard(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
):
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={"current_user": current_user},
    )

@web_router.get("/tickets")
def tickets_page(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
):
    return templates.TemplateResponse(
        request=request,
        name="tickets.html",
        context={"current_user": current_user},
    )


@web_router.get("/tickets/{ticket_id}")
def ticket_detail_page(
    ticket_id: int,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
):
    return templates.TemplateResponse(
        request=request,
        name="ticket_detail.html",
        context={
            "current_user": current_user,
            "ticket_id": ticket_id,
        },
    )
@web_router.get("/staff")
def staff_page(
    request: Request,
    current_user: Annotated[
        User,
        Depends(require_roles("support_agent", "support_lead")),
    ],
    ticket_id: int | None = None,
):
    return templates.TemplateResponse(
        request=request,
        name="staff.html",
        context={
            "current_user": current_user,
            "ticket_id": ticket_id,
        },
    )

@web_router.get("/assistant")
def assistant_page(
    request: Request,
    current_user: Annotated[User, Depends(require_roles("customer"))],
):
    return templates.TemplateResponse(
        request=request,
        name="assistant.html",
        context={"current_user": current_user},
    )