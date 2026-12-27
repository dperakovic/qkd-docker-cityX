# Base image for hosts with access to a container registry. Equivalent to build_base.sh, which builds the same
# Python 3.13 environment with `docker import` on hosts without registry access (as used for the paper's runs).
# For long-term reproducibility, pin the image by digest: FROM python:3.13-slim@sha256:<digest>
FROM python:3.13-slim
COPY requirements.lock /tmp/requirements.lock
RUN pip install --no-cache-dir -r /tmp/requirements.lock && rm /tmp/requirements.lock
ENV LANG=C.UTF-8
