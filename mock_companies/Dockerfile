# 회사 하나의 코드만 담는 이미지. 표준 라이브러리만 쓰므로 pip 설치가 없다.
#   docker build --build-arg COMPANY=garam -t mock-erp/garam .
FROM python:3.12-slim
ARG COMPANY
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MOCK_ERP_DATA=/data
WORKDIR /app
COPY kit/ kit/
COPY run.py .
COPY ${COMPANY}/ ${COMPANY}/
RUN useradd -r -u 10001 erp && mkdir -p /data && chown erp /data
USER erp
VOLUME ["/data"]
