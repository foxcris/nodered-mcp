FROM python:3.12-slim

# Sicherheitsupdates des Base-Images einspielen (Trivy-Gate im CI failt sonst
# auf CRITICAL/HIGH in den Debian-Paketen des slim-Images)
RUN apt-get update \
 && apt-get upgrade -y \
 && apt-get install -y --no-install-recommends openssl \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
 && useradd -m -u 1000 mcp
COPY entrypoint.py /app/entrypoint.py
USER mcp
EXPOSE 8000
CMD ["python3", "/app/entrypoint.py"]
