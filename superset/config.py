"""Configuration for the loopback-only course demo."""

import os
from urllib.parse import quote_plus

SQLALCHEMY_DATABASE_URI = (
    "postgresql+psycopg2://edtech_meta:"
    + quote_plus(os.environ["METADATA_PASSWORD"])
    + "@warehouse:5432/superset"
)
SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]
FEATURE_FLAGS = {"DASHBOARD_RBAC": True}
PUBLIC_ROLE_LIKE = "Gamma"
WTF_CSRF_ENABLED = True
