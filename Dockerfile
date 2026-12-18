FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DEVOPS_HISTORY_FILE=/state/history.json

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system devops \
    && useradd --system --gid devops --create-home devops \
    && install -d -o devops -g devops /state

COPY app.py agent.py github_api.py generate_dataset.py train_baseline.py ./
COPY .github/workflows/ci.yml .github/workflows/ci.yml

USER devops
EXPOSE 8501
HEALTHCHECK --interval=15s --timeout=3s --start-period=5s \
  CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8501/_stcore/health', timeout=2).close()"]
CMD ["python", "-m", "streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
