FROM ubuntu:22.04
FROM python:3.11.4

LABEL maintainer="cna81136@ust21.co.kr"
LABEL version="1.0"

RUN apt-get update && apt-get install -y --no-install-recommends 
RUN apt-get install -y python3-pip python3-capstone build-essential cron

WORKDIR /app/src
COPY requirements.txt /app
RUN pip install -r /app/requirements.txt

COPY . /app
RUN apt-get install nano

CMD [ "python", "main.py"]