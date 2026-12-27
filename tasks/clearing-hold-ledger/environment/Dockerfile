FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
COPY app /task/environment/app
# Local runs leave outputs in app/, including the reference's own scores.
RUN rm -rf /task/environment/app/artifacts /task/environment/app/clearing_state.json
WORKDIR /task
