# 서비스 하나의 코드만 담는 이미지. 서비스마다 따로 빌드·배포한다.
#   docker build --build-arg COMPANY=garam --build-arg SERVICE=purchase -t mock-erp/garam-purchase:dev .
FROM python:3.12-slim
ARG COMPANY
ARG SERVICE
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MOCK_ERP_DATA=/data MOCK_ERP_SERVICE=${COMPANY}.${SERVICE}
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY kit/ kit/
COPY run.py .
COPY ${COMPANY}/__init__.py ${COMPANY}/common.py ${COMPANY}/
COPY ${COMPANY}/${SERVICE}/ ${COMPANY}/${SERVICE}/
RUN useradd -r -u 10001 erp && mkdir -p /data && chown erp /data
USER erp
VOLUME ["/data"]
CMD ["python", "-B", "run.py", "--host", "0.0.0.0"]
