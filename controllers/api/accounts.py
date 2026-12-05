from flask import abort, g

from controllers.api import api
from controllers.api.contracts import body, profile
from services import token_service
from services.auth_service import AuthenticationError, AuthService, DuplicateAccountError


def credentials(*fields):
    data = body(*fields)
    if any(not isinstance(value, str) or not value or len(value) > 4096 for value in data.values()):
        abort(400, "Credentials must be nonempty strings of at most 4096 characters.")
    for value in data.values():
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            abort(400, "Credentials must be valid Unicode text.")
        if "\x00" in value:
            abort(400, "Credentials cannot contain null characters.")
    return data


@api.post("/auth/register")
def register():
    try:
        user = AuthService().register(**credentials("email", "username", "password"))
    except DuplicateAccountError as exc:
        abort(409, str(exc))
    except ValueError as exc:
        abort(400, str(exc))
    return {"user": profile(user)}, 201


@api.post("/auth/login")
def login():
    try:
        user = AuthService().authenticate(**credentials("email", "password"))
    except (AuthenticationError, ValueError):
        abort(401, "Invalid email address or password.")
    return token_service.issue(user.id)


@api.get("/auth/me")
def me():
    from services.progression_service import reader_level
    return {"user": profile(g.api_token.user), "level":reader_level(g.reader_id)}


@api.post("/auth/logout")
def logout():
    token_service.revoke(g.api_token)
    return "", 204
