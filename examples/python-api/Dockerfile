FROM python:3.13-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -e ".[dev]"
RUN useradd --create-home app
USER app
EXPOSE 3000
CMD ["python", "-m", "python_api"]
