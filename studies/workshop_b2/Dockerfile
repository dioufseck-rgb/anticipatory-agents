FROM python:3.12-slim
WORKDIR /app
COPY studies/model_build/vendor/pypdevs-2.4.2-py3-none-any.whl /app/
RUN echo 'd11e66034f2bf278ebee7fae2297b7e87c706cbd50493bb2b0195701fb9479cb  /app/pypdevs-2.4.2-py3-none-any.whl' | sha256sum -c - && pip install --no-index /app/pypdevs-2.4.2-py3-none-any.whl
COPY studies/workshop_b2/worker.py /app/worker.py
ENV PYTHONDONTWRITEBYTECODE=1
USER 65534:65534
