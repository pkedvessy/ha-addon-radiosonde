ARG BUILD_FROM
FROM ${BUILD_FROM}

# The upstream image already contains auto_rx, the decoders, librtlsdr
# (built with DETACH_KERNEL_DRIVER=ON, so the DVB-T driver is detached
# automatically) and tini. We only add the Home Assistant launcher.
COPY run.py /run.py

WORKDIR /opt/auto_rx
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python3", "/run.py"]
