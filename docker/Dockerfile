FROM python:3.9-slim-buster

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY data_stager.py .

RUN mkdir -p /app/data/raw /app/data/staged

CMD ["python", "data_stager.py"]