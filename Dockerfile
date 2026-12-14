FROM python:3.11-slim

WORKDIR /app

# CPU 전용 PyTorch 를 먼저 설치한다. (GPU 환경에서는 이 줄을 환경에 맞는 설치 명령으로 바꾼다.)
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY mlplatform ./mlplatform
COPY examples ./examples
COPY train.py engine.py ./

ENV PYTHONUNBUFFERED=1
CMD ["python", "engine.py"]
