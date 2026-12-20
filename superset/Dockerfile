FROM apache/superset:6.1.0
USER root
RUN uv pip install --python /app/.venv/bin/python --no-cache psycopg2-binary==2.9.11
USER superset
COPY config.py initialize.py start-web.sh edtech-dashboard.zip /opt/edtech/
