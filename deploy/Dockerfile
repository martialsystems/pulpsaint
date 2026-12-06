# Hosted renderer: the real pulpsaint package behind its own small HTTP server.
# (deploy/build_image.sh builds the same image without a Docker daemon.)
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN pip install --no-cache-dir numpy pillow fonttools
COPY dist/pulpsaint-*.whl /tmp/
RUN pip install --no-cache-dir --no-deps /tmp/pulpsaint-*.whl && rm /tmp/*.whl
EXPOSE 8080
CMD ["python", "-m", "pulpsaint", "serve", "--host", "0.0.0.0", "--port", "8080"]
