# Image of the distributed runner (distsys/): coordinator, workers, model replicas and load balancers all run from it.
# Build from the repo root: docker build -t promoter-distsys .
FROM python:3.11-slim
RUN pip install --no-cache-dir torch==2.11.0 --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir numpy==2.4.6 scikit-learn==1.9.1 pandas==3.1.1
WORKDIR /app
COPY distsys/ distsys/
COPY explain/__init__.py explain/tiny_cnn.py explain/
COPY models/ models/
COPY scripts/analysis_position_cnn.py scripts/
ENV PYTHONUNBUFFERED=1
ENTRYPOINT ["python", "-m", "distsys.cli"]
