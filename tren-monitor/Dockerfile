FROM fedora:44

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Europe/Madrid

WORKDIR /app

RUN dnf install -y --setopt=install_weak_deps=False python3-pip tzdata \
    && dnf clean all

COPY requirements.txt .
RUN python3 -m pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python3", "monitor.py"]
