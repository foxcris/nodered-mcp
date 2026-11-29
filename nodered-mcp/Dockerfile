# Add-on-Image: nutzt das veröffentlichte ghcr-Image (Updates = Add-on neu bauen)
FROM ghcr.io/foxcris/nodered-mcp:latest

COPY run.sh /run.sh
RUN chmod +x /run.sh

CMD ["/run.sh"]
