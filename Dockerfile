FROM python:3.12-slim

# Sicherheitsupdates des Base-Images einspielen (Trivy-Gate im CI failt sonst
# auf CRITICAL/HIGH in den Debian-Paketen des slim-Images)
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
