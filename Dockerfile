FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY data/california.csv data/
COPY backend/__init__.py backend/config.py backend/model.py backend/train.py backend/
RUN python -m backend.train
COPY backend/ backend/
COPY data/cities.json data/california.json data/
EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
