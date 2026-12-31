FROM python:3.12-slim

RUN useradd --create-home worker
WORKDIR /home/worker/service
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
USER worker

CMD ["python", "-m", "app.agent", "start"]
