FROM eclipse-mosquitto:2.1.4-alpine

WORKDIR /lab
COPY broker/ ./
COPY samples/ ./samples/
RUN umask 077 \
    && cp users.lab passwords \
    && mosquitto_passwd -U passwords \
    && chown mosquitto:mosquitto passwords acl \
    && chmod 0600 passwords acl

USER mosquitto
ENTRYPOINT ["/usr/sbin/mosquitto"]
CMD ["-c", "mosquitto.conf"]
