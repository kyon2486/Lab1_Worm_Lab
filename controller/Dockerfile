FROM python:3.9-slim
RUN pip install --no-cache-dir "setuptools<58" "pip<24"
RUN pip install --no-cache-dir ryu eventlet==0.30.2
WORKDIR /app
COPY detector.py .
EXPOSE 6653
CMD ["ryu-manager", "--ofp-tcp-listen-port", "6653", "detector.py"]
