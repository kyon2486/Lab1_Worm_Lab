FROM python:3.12-slim
WORKDIR /app
COPY device.py .
CMD ["python3", "-u", "device.py"]
