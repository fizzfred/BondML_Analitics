FROM python:3.11-slim
WORKDIR /app
COPY market_data/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY __init__.py dataset_contract.py files.py logging_config.py /app/services/
COPY market_data /app/services/market_data
ENTRYPOINT ["python", "-m", "services.market_data.cli"]
