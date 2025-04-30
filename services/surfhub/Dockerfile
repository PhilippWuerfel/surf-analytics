# ----- BASE STAGE -----
FROM python:3.11.9-slim AS base

# set up environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# set work directory
WORKDIR /app

# install and update dependencies
RUN apt-get update && apt-get upgrade -y && apt-get install -y build-essential

# copy project packages and requirements
COPY ./requirements.txt .
# install packages and requirements
RUN pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt

# ----- DEV STAGE -----
FROM base AS dev
COPY . /app

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# ----- PROD STAGE -----
# FROM base AS prod
# COPY . /app

# # create a non-root user and switch to it
# RUN useradd produser
# USER produser

# handle static files
# server
