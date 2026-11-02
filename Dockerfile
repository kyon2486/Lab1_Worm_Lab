FROM python:3.12-slim
WORKDIR /app
COPY listener.py .
CMD ["python3", "-u", "listener.py"]
