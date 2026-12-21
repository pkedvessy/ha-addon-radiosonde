ARG BUILD_FROM
FROM ${BUILD_FROM}

# nginx translates Home Assistant Ingress (X-Ingress-Path) into the
# X-Forwarded-Prefix header that auto_rx's web server already understands.
RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx-light \
    && rm -rf /var/lib/apt/lists/* /etc/nginx/sites-enabled/*

# The upstream image already contains auto_rx, the decoders, librtlsdr
# (built with DETACH_KERNEL_DRIVER=ON, so the DVB-T driver is detached
# automatically) and tini. We only add the Home Assistant launcher.
COPY run.py /run.py
COPY nginx.conf.template /etc/nginx/ingress.conf.template

WORKDIR /opt/auto_rx
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python3", "/run.py"]
