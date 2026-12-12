FROM python:3.13-slim

# Sicherheitsupdates des Base-Images einspielen (Trivy-Gate im CI failt sonst
# auf CRITICAL/HIGH in den Debian-Paketen des slim-Images).
# APT_BUST bustet den Build-Cache (gha) dieser Schicht — sonst wird eine
# veraltete apt-Schicht aus dem Cache gezogen, wenn das Base-Image-Tag stehen
# bleibt, obwohl Debian Sicherheitsfixes released hat (z. B. openssl 3.5.10).
ARG APT_BUST="1"
RUN apt-get update \
 && apt-get upgrade -y \
 && apt-get install -y --no-install-recommends openssl \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY entrypoint.py /app/entrypoint.py
# Läuft als root: der Supervisor legt /data/options.json mit root-UID an —
# ein Non-Root-User bekommt Permission denied (HA-Add-ons laufen standardmäßig als root).
EXPOSE 8000
CMD ["python3", "/app/entrypoint.py"]
