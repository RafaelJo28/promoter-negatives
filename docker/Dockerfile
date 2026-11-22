# One image for every worker, the status page and the model service, so all runs use identical software.
# On the GPU servers build with a CUDA-enabled base, e.g. --build-arg BASE_IMAGE=pytorch/pytorch:<tag>-cuda<ver>-cudnn<ver>-runtime
# and drop the torch line from docker/requirements-container.txt, because the base already carries torch.
ARG BASE_IMAGE=python:3.11-slim
FROM ${BASE_IMAGE}
WORKDIR /app
COPY docker/requirements-container.txt /app/requirements-container.txt
RUN pip install --no-cache-dir --default-timeout=120 --retries 10 -r requirements-container.txt
COPY configs /app/configs
COPY models /app/models
COPY pipeline /app/pipeline
COPY scripts/run_pipeline.py /app/scripts/run_pipeline.py
ENV PYTHONUNBUFFERED=1
ENTRYPOINT ["python", "scripts/run_pipeline.py"]
CMD ["worker"]
