FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
COPY pristine/ /grading/
COPY grade.py harbor_grade.py isolate.py eval_labels.csv hidden_eval.csv hidden_labels.csv /grading/tests/
COPY test.sh /tests/test.sh
# Submitted code runs as nobody and must not read the grader or its answers.
RUN chmod -R go-rwx /grading /tests
WORKDIR /grading
