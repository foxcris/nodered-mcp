# Add-on-Image: nutzt das veröffentlichte ghcr-Image (Updates = Add-on neu bauen)
FROM ghcr.io/foxcris/nodered-mcp:latest

# --chmod statt RUN chmod: der Supervisor-Build erlaubt kein chmod zur Build-Zeit
COPY --chmod=0755 run.sh /run.sh

# Labels (Pflicht laut developers.home-assistant.io/docs/apps/configuration,
# wenn nicht die HA-GitHub-Builder-Actions verwendet werden)
LABEL \
    io.hass.type="app" \
    io.hass.name="nodered-mcp" \
    io.hass.description="MCP-Server für Node-RED mit Bearer-Auth-Front-Proxy" \
    io.hass.url="https://github.com/foxcris/nodered-mcp" \
    org.opencontainers.image.title="nodered-mcp" \
    org.opencontainers.image.description="MCP-Server für Node-RED (ljmerza/nodered-mcp) mit Bearer-Auth-Front-Proxy" \
    org.opencontainers.image.source="https://github.com/foxcris/nodered-mcp"

CMD ["/run.sh"]
