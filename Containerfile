ARG UBI_PYTHON_IMAGE=registry.access.redhat.com/ubi10/python-312-minimal@sha256:197e8170da0b14d401963758cbfee795f5941af01ba8976061b41fea226ca17c
ARG UV_IMAGE=ghcr.io/astral-sh/uv@sha256:0d127b3a7049b879a6e18a79c7f33fea59aa83c226464248f89cfb716a6b96f5

FROM ${UV_IMAGE} AS uv

FROM ${UBI_PYTHON_IMAGE} AS builder

WORKDIR /opt/app-root/src

COPY --from=uv /uv /uvx /bin/
COPY --chown=1001:0 pyproject.toml uv.lock README.md LICENSE.txt ./
COPY --chown=1001:0 src ./src

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

RUN uv sync --locked --no-dev --no-editable


FROM builder AS test-builder

COPY --chown=1001:0 tests ./tests
RUN uv sync --locked --group dev --no-editable


FROM ${UBI_PYTHON_IMAGE} AS runtime-base

ARG PRINCE_VERSION=16.2
ARG PRINCE_RPM_URL=https://www.princexml.com/download/prince-16.2-1.almalinux10.x86_64.rpm
ARG PRINCE_RPM_SHA256=d6506343044d88a6246067ac3550a14391c6baa35c289c034385ab7fdf6c8218

USER 0

RUN microdnf install -y --setopt=install_weak_deps=0 \
        dejavu-sans-fonts \
        dejavu-sans-mono-fonts \
        dejavu-serif-fonts \
        fontconfig \
        freetype \
        giflib \
        lcms2 \
        libjpeg-turbo \
        libpng \
        libtiff \
        libwebp \
        libxml2 \
        openssl-libs \
    && python3 -c "import urllib.request; urllib.request.urlretrieve('${PRINCE_RPM_URL}', '/tmp/prince.rpm')" \
    && echo "${PRINCE_RPM_SHA256}  /tmp/prince.rpm" | sha256sum -c - \
    && rpm -Uvh /tmp/prince.rpm \
    && test "$(prince --version | awk 'NR == 1 {print $2}')" = "${PRINCE_VERSION}" \
    && microdnf clean all \
    && rm -rf /tmp/prince.rpm /var/cache/dnf

WORKDIR /opt/app-root/src

COPY docker.ini .


FROM runtime-base AS test

COPY --from=uv /uv /uvx /bin/
COPY --from=test-builder --chown=1001:0 /opt/app-root/src/.venv .venv
COPY --from=test-builder --chown=1001:0 /opt/app-root/src/tests tests

ENV PATH="/opt/app-root/src/.venv/bin:${PATH}" \
    UV_PYTHON_DOWNLOADS=0

USER 1001

CMD ["pytest", "--cov=princexmlserver"]


FROM runtime-base AS production

COPY --from=builder --chown=1001:0 /opt/app-root/src/.venv .venv

ENV PATH="/opt/app-root/src/.venv/bin:${PATH}"

USER 1001

EXPOSE 6543

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:6543/healthz', timeout=3).read()" || exit 1

CMD ["pserve", "/opt/app-root/src/docker.ini", "use_redis=false", "redis_host=localhost", "log_level=INFO"]
