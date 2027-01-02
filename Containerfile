FROM docker.io/library/python:3.13-slim-trixie@sha256:608ead88b4be5e5f73e861b3fc7cc07076c9565a907051140a252e4d7be36534 AS builder
WORKDIR /build
COPY evaluation/container/dashboard-requirements.txt ./
RUN python -m pip install --no-deps --no-cache-dir --disable-pip-version-check --require-hashes --only-binary=:all: --target=/vendor -r dashboard-requirements.txt
COPY pages/images/ax3l.png pages/images/
COPY evaluation/ evaluation/
RUN python -B evaluation/build_dashboard.py --plotly /vendor/plotly/package_data/plotly.min.js > index.html

FROM docker.io/library/python:3.13-slim-trixie@sha256:608ead88b4be5e5f73e861b3fc7cc07076c9565a907051140a252e4d7be36534
WORKDIR /app
COPY --from=builder /build/index.html ./
COPY evaluation/serve_dashboard.py ./
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["python", "-IB", "/app/serve_dashboard.py"]
