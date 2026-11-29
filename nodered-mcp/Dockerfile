# Add-on-Image: nutzt das veröffentlichte ghcr-Image (Updates = Add-on neu bauen)
FROM ghcr.io/foxcris/nodered-mcp:latest

# --chmod statt RUN chmod: der Supervisor-Build erlaubt kein chmod zur Build-Zeit
COPY --chmod=0755 run.sh /run.sh

CMD ["/run.sh"]
