# ----- BASE BUILD STAGE -----
FROM python:3.11.9-slim AS builder

# set work directory
WORKDIR /app

# set up environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

RUN apt-get update \
    # dependencies for building Python packages
    && apt-get install -y build-essential

# copy project packages and requirements
COPY ./requirements.txt .
# install packages and requirements
RUN pip install --upgrade pip
RUN pip install -r requirements.txt
# RUN pip install --no-cache-dir -r requirements.txt

# copy application files
COPY . .

# ----- DEV STAGE -----
FROM builder AS dev
# setup env vars
ENV LOG=1
# copy and install test requirements
COPY ./requirements_test.txt .
RUN pip install -r requirements_test.txt

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# # ----- TEST STAGE -----
# Stages used for testing later in CI/CD pipeline
FROM builder AS test
# setup env vars
ENV LOG=1
# copy and install test requirements
COPY ./requirements_test.txt .
RUN pip install -r requirements_test.txt
COPY ./tests .
CMD ["python", "-m", "pytest"]

# # ----- PROD STAGE -----
FROM builder AS prod
# usually you would copy app files, but for here we just copy test files
# setup env vars
ENV LOG=0
# create a non-root user and switch to it
RUN useradd produser
USER produser

# TODO handle static files
# TODO setup proper server (e.g. gunicorn)
