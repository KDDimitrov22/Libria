"""Versioned JSON interface; private endpoints accept bearer credentials only."""
import re

from flask import Blueprint, abort, current_app, g, jsonify, request
from werkzeug.exceptions import HTTPException

from extensions import csrf, db
from services import token_service

api = Blueprint("api", __name__, url_prefix="/api/v1")
csrf.exempt(api)
_PUBLIC = {"api.register", "api.login", "api.books", "api.book", "api.openapi"}


@api.before_request
def authenticate():
    if any(not 1 <= value <= 2147483647 for value in (request.view_args or {}).values()):
        abort(404, "Resource not found.")
    if request.endpoint in _PUBLIC or request.method == "OPTIONS":
        return
    match = re.fullmatch(r"Bearer ([a-zA-Z0-9_-]{43})", request.headers.get("Authorization", ""), re.I)
    token = token_service.resolve(match[1]) if match else None
    if token is None:
        abort(401, "A valid bearer token is required.")
    g.api_token = token
    g.reader_id = token.user_id


@api.before_request
def validate_request_shape():
    if request.endpoint not in {"api.books", "api.recommendations", "api.journal_view"} and request.args:
        abort(400, "Unexpected query parameters.")
    if (request.method in {"DELETE", "GET", "HEAD"} or
            request.endpoint in {"api.logout", "api.favorite"}) and request.stream.read(1):
        abort(400, "This operation expects an empty request body.")


@api.errorhandler(Exception)
def unexpected_error(error):
    if isinstance(error, HTTPException):
        return http_error(error)
    db.session.rollback()
    current_app.logger.exception("API request failed")
    return {"error": {"code": 500, "message": "Internal server error."}}, 500


def is_api_request():
    return request.path == "/api" or request.path.startswith("/api/")


@api.after_app_request
def prevent_caching(response):
    if is_api_request():
        response.headers["Cache-Control"] = "no-store"
    return response


@api.app_errorhandler(HTTPException)
def http_error(error):
    # Routing errors such as 404/405 occur before Flask selects a blueprint.
    if not is_api_request():
        return error
    response = error.get_response()
    response.data = jsonify(error={"code": error.code, "message": error.description}).data
    response.content_type = "application/json"
    if error.code == 401:
        response.headers["WWW-Authenticate"] = 'Bearer realm="Libria"'
    return response


from controllers.api import accounts, catalogue, library, recognition  # noqa: E402,F401
