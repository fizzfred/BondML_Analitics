FROM python:3.11-slim
WORKDIR /app
COPY training/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY __init__.py dataset_contract.py files.py logging_config.py json_files.py /app/services/
COPY training /app/services/training
ENTRYPOINT ["python", "-m", "services.training.cli"]
