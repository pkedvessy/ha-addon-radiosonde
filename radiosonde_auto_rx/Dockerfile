ARG BUILD_FROM

# --- librtlsdr without "reattach kernel driver" ------------------------------
# Home Assistant OS loads the DVB-T TV driver (dvb_usb_rtl28xxu), which can't be
# blacklisted from an add-on. The upstream image's librtlsdr detaches it when a
# tool opens the dongle, but hands the dongle back to it on every close. The TV
# driver then re-initialises the dongle (including the bias-tee GPIO) and polls
# it every 200 ms, after every scan, until the dongle locks up. This build
# detaches the TV driver once and never re-attaches it.
FROM ${BUILD_FROM} AS librtlsdr
ARG LIBRTLSDR_VERSION=v2.0.3
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential cmake pkg-config git ca-certificates libusb-1.0-0-dev \
    && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch "${LIBRTLSDR_VERSION}" https://github.com/steve-m/librtlsdr.git /src \
    && cd /src \
    && test "$(grep -c 'if (dev->driver_active) {' src/librtlsdr.c)" = 1 \
    && sed -i 's|if (dev->driver_active) {|if (0) { /* ha-addon: never hand the dongle back to the DVB-T driver */|' src/librtlsdr.c \
    && mkdir build && cd build \
    && cmake -DCMAKE_INSTALL_PREFIX=/target/usr/local -DDETACH_KERNEL_DRIVER=ON -Wno-dev .. \
    && make -j"$(nproc)" \
    && make install

# --- Add-on image ------------------------------------------------------------
FROM ${BUILD_FROM}

# Replace the upstream librtlsdr and rtl_* tools with the build above.
COPY --from=librtlsdr /target/ /
RUN ldconfig

# nginx translates Home Assistant Ingress (X-Ingress-Path) into the
# X-Forwarded-Prefix header that auto_rx's web server already understands.
RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx \
    && rm -rf /var/lib/apt/lists/* /etc/nginx/sites-enabled/*

# The upstream image already contains auto_rx, the decoders and tini.
# We only add the Home Assistant launcher.
COPY run.py /run.py
COPY nginx.conf.template /etc/nginx/ingress.conf.template

WORKDIR /opt/auto_rx
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python3", "/run.py"]
