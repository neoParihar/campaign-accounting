from flask import Blueprint

bp = Blueprint("committees", __name__)

from . import routes  # noqa