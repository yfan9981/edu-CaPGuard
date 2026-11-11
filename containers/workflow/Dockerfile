FROM python@sha256:db20d8506e2f15b6db39b40b6015ca46bae855dec6dd326d462cfe79ae972893
COPY requirements.txt /opt/capguard/requirements.txt
RUN python -m pip install --no-cache-dir --only-binary=:all: --no-deps \
    --report /opt/capguard/install-report.json -r /opt/capguard/requirements.txt \
    && python -m pip check
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
