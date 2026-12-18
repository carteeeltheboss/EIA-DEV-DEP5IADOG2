"""Exemples synthétiques, écrits par type d'erreur (pas de vrais logs privés)."""
import json
from pathlib import Path

ROOT = Path(__file__).parent
# 12 exemples d'entraînement + 3 exemples de test distincts par catégorie.
CASES = {
"python_dependency": (
"Une dépendance Python manque.", "Identifier le paquet manquant et l'ajouter à requirements.txt, puis relancer.", "CREATE_PR", [
"ModuleNotFoundError: No module named 'pytest'",
"ModuleNotFoundError: No module named 'requests'",
"ImportError: No module named flask",
"ModuleNotFoundError: No module named 'pandas'",
"ModuleNotFoundError: No module named 'httpx'",
"ModuleNotFoundError: No module named 'yaml'",
"ImportError: No module named fastapi",
"ModuleNotFoundError: No module named 'numpy'",
"ModuleNotFoundError: No module named 'dotenv'",
"ModuleNotFoundError: No module named 'uvicorn'",
"ModuleNotFoundError: No module named 'jinja2'",
"ImportError: No module named sqlalchemy",
"ModuleNotFoundError: No module named 'rich'",
"ImportError: No module named click",
"ModuleNotFoundError: No module named 'pydantic'"]),
"test_failure": (
"Un test automatique échoue.", "Lire l'assertion, reproduire le test localement et corriger le comportement du code.", "REVIEW", [
"FAILED tests/test_math.py::test_add - AssertionError: assert 4 == 5",
"pytest: 1 failed, 8 passed; expected status 200, got 500",
"AssertionError: expected True but got False in test_login",
"FAIL src/cart.test.js: expected total 10 received 12",
"AssertionError: assert user.name == 'Alice'",
"Tests run: 12, Failures: 1; expected 3 but was 2",
"pytest FAILED test_missing_input: DID NOT RAISE ValueError",
"Jest: 1 failed; Expected array length 2 Received 3",
"unittest FAIL: test_discount; 50 != 45",
"Test suite failed: snapshot does not match",
"AssertionError: expected 201 got 400",
"FAILED tests/test_api.py::test_empty_response",
"pytest FAILED test_tax - AssertionError: assert 19 == 20",
"Jest FAIL: expected 'active', received 'pending'",
"Tests run: 20, Failures: 2; assertEquals failed"]),
"configuration": (
"Un fichier de configuration contient une erreur.", "Vérifier la syntaxe et les champs exigés dans le fichier indiqué.", "REVIEW", [
"Invalid workflow file .github/workflows/ci.yml: Unexpected value 'step'",
"yaml.scanner.ScannerError: mapping values are not allowed here",
"Error: Invalid JSON in package.json at position 42",
"YAML parsing error: did not find expected key",
"docker compose config: additional property servicesx is not allowed",
"Invalid configuration: unknown option build.target",
"Failed to parse pyproject.toml: Expected '=' after a key",
"Error loading config.json: unexpected end of JSON input",
"Invalid workflow: required property runs-on is missing",
"nginx: [emerg] unknown directive in nginx.conf",
"YAML error: found duplicate key 'jobs'",
"configuration error: invalid port value 'abc'",
"Invalid YAML: could not find expected ':'",
"TOMLDecodeError: Invalid value in pyproject.toml",
"Workflow validation failed: unexpected key 'runner'"]),
"missing_env": (
"Une variable d'environnement ou un secret requis manque.", "Configurer la variable dans les secrets ou variables de CI sans afficher sa valeur.", "REVIEW", [
"KeyError: 'DATABASE_URL'",
"Error: environment variable API_KEY is not set",
"Missing required environment variable JWT_SECRET",
"RuntimeError: SECRET_KEY must be configured",
"Error: AWS_REGION is undefined",
"Error: required env var PORT missing",
"Configuration error: MONGO_URI is empty",
"Fatal: REDIS_URL environment variable not found",
"Missing input: token (GitHub Actions secret)",
"ValueError: SMTP_PASSWORD is required",
"Error: missing environment variable SENTRY_DSN",
"RuntimeError: OPENAI_API_KEY not configured",
"Error: required secret DEPLOY_TOKEN is missing",
"KeyError: 'APP_ENV'",
"Missing required environment variable DB_HOST"]),
"network": (
"Une opération réseau a échoué, possiblement de façon temporaire.", "Vérifier la connexion et le service distant; relancer une fois si le problème est temporaire.", "RERUN", [
"pip download: ReadTimeoutError: HTTPSConnectionPool read timed out",
"npm ERR! code ETIMEDOUT",
"curl: (28) Operation timed out after 30000 milliseconds",
"git fetch: Could not resolve host: github.com",
"npm ERR! code ETIMEDOUT while fetching package",
"npm ERR! code ECONNRESET while fetching package",
"registry request failed: temporary failure in name resolution",
"HTTP 503 Service Unavailable fetching artifact",
"Error: connection reset by peer during dependency download",
"download failed: DNS lookup timeout",
"fatal: unable to access remote: Connection timed out",
"HTTP 502 Bad Gateway from package mirror",
"curl: (6) Could not resolve host: registry.npmjs.org",
"HTTP 504 Gateway Timeout fetching package",
"pip: Retry after NewConnectionError: connection refused"]),
"node_dependency": (
"Une dépendance JavaScript manque ou son verrou est incohérent.", "Vérifier package.json et package-lock.json, puis installer ou synchroniser les dépendances.", "REVIEW", [
"Error: Cannot find module 'express'",
"npm ERR! code ERESOLVE unable to resolve dependency tree",
"npm ci can only install when package.json and package-lock.json are in sync",
"Error: Cannot find module 'vite'",
"npm ERR! missing: react@18.2.0, required by app",
"Module not found: Can't resolve 'axios'",
"npm ERR! code ETARGET No matching version found",
"ERR_PNPM_OUTDATED_LOCKFILE Cannot install with frozen-lockfile",
"yarn error Your lockfile needs to be updated",
"Error [ERR_MODULE_NOT_FOUND]: Cannot find package 'dotenv'",
"npm ERR! peer dependency conflict",
"npm ERR! missing script dependencies: webpack not installed",
"Error: Cannot find module 'typescript'",
"npm ci error: Missing lodash from lock file",
"ERR_MODULE_NOT_FOUND: Cannot find package 'zod'"]),
"build": (
"La compilation ou la construction du projet échoue.", "Lire le fichier et la ligne signalés, corriger le code puis relancer la compilation.", "REVIEW", [
"SyntaxError: invalid syntax in app.py line 12",
"TypeScript TS2322: Type string is not assignable to type number",
"javac error: cannot find symbol class User",
"Build failed: unexpected token in src/main.js",
"IndentationError: expected an indented block",
"error TS2304: Cannot find name 'result'",
"Compilation failed: incompatible types int cannot be converted to String",
"SyntaxError: unterminated string literal",
"error: expected ';' before return",
"TypeError: build plugin received invalid argument",
"vite build error: Unexpected end of input",
"Gradle compilation failed: unresolved reference",
"SyntaxError: invalid syntax at line 29",
"TS2345: Argument of type number is not assignable to parameter of type string",
"javac: error: missing return statement"]),
"docker": (
"La construction ou l'exécution de l'image Docker échoue.", "Vérifier le Dockerfile, le contexte de build et la disponibilité de l'image de base.", "REVIEW", [
"failed to solve: failed to read dockerfile: open Dockerfile: no such file",
"COPY failed: file not found in build context",
"docker build: manifest for python:invalid not found",
"failed to compute cache key: /requirements.txt not found",
"Error response from daemon: invalid reference format",
"docker: Error response from daemon: image not found",
"BuildKit error: failed to calculate checksum of ref",
"failed to solve: process /bin/sh exited with code 127",
"Cannot connect to the Docker daemon at unix:///var/run/docker.sock",
"Dockerfile parse error: unknown instruction RUNN",
"docker build: no matching manifest for linux/amd64",
"exec format error starting container",
"COPY package.json: file not found in context",
"failed to solve: Dockerfile is empty",
"docker: image operating system windows cannot be used on this platform"]),
"deployment": (
"Le service déployé ne passe pas les vérifications.", "Examiner les logs du service et revenir à une version stable si le déploiement de démonstration est en échec.", "ROLLBACK", [
"Deployment failed: health check returned HTTP 500",
"Service rollout timed out: readiness probe failed",
"Deploy failed: application did not start on port 8080",
"Deployment failed: new release crash loop",
"Health check failed: service returned 503 after release",
"Release verification failed: status unhealthy",
"Deployment error: container exited immediately after rollout",
"Rollout failed: zero healthy instances",
"Deploy: smoke test returned HTTP 502",
"Deployment failed: readiness endpoint did not respond",
"New version failed post-deploy validation",
"Deploy stage failed: application health is critical",
"Release failed: /health returned 503",
"Deployment verification failed: readiness check timed out",
"Rollout aborted: new release failed smoke tests"]),
"permissions": (
"Le processus n'a pas les permissions nécessaires.", "Vérifier les droits du token ou du compte, sans élargir les permissions inutilement.", "REVIEW", [
"GitHub API: 403 Resource not accessible by integration",
"Permission denied (publickey) during git push",
"HTTP 401 Unauthorized uploading artifact",
"Error: EACCES permission denied writing /app",
"denied: requested access to the resource is denied",
"remote: Write access to repository not granted",
"403 Forbidden: insufficient OAuth scope",
"fatal: Authentication failed for repository",
"Error: access denied to deployment environment",
"PermissionError: [Errno 13] Permission denied",
"Registry error: unauthorized: authentication required",
"GitHub Actions: token lacks contents: write permission",
"HTTP 403 Forbidden creating release",
"Error: access denied for service account",
"fatal: could not read Username: terminal prompts disabled"]),
"resources": (
"Le runner manque de ressources (mémoire ou espace disque).", "Libérer de l'espace ou ajuster les ressources, puis vérifier avant de relancer.", "REVIEW", [
"OSError: [Errno 28] No space left on device",
"JavaScript heap out of memory",
"Process completed with exit code 137 (OOMKilled)",
"fatal error: out of memory",
"Disk quota exceeded while extracting artifact",
"Cannot allocate memory",
"Runner disk space exhausted",
"MemoryError: unable to allocate array",
"FATAL ERROR: Reached heap limit Allocation failed",
"write error: No space left on device",
"Container terminated: OOMKilled",
"Java OutOfMemoryError: Java heap space",
"ENOSPC: no space left on device",
"Killed process due to memory limit",
"Error: insufficient disk space for build cache"]),
"unknown": (
"Les logs ne permettent pas de déterminer la cause.", "Consulter le job complet ou demander une investigation humaine.", "REVIEW", [
"Process completed with exit code 1.",
"Error: unknown failure",
"Job failed without additional output",
"Build unsuccessful",
"An unexpected error has occurred",
"Task returned non-zero exit status",
"Error details unavailable",
"Step failed; see full logs",
"Command exited with code 2",
"Pipeline terminated unexpectedly",
"Failure reason not provided",
"Operation unsuccessful",
"Job exited with status 1; no diagnostic message",
"Unknown runner error",
"Task failed: output unavailable"])
}

def dataset_rows():
    rows = {"train": [], "test": []}
    for category, (cause, fix, action, logs) in CASES.items():
        for i, log in enumerate(logs):
            step = {"deployment":"Deploy", "python_dependency":"Test Python",
                    "test_failure":"Tests", "node_dependency":"Install dependencies",
                    "docker":"Build image"}.get(category, "CI job")
            row = {"log": log, "step": step, "category": category,
                   "cause": cause, "solution": fix, "action": action}
            rows["train" if i < 12 else "test"].append(row)
    return rows


def generate():
    rows = dataset_rows()
    (ROOT / "data").mkdir(exist_ok=True)
    for split, entries in rows.items():
        with open(ROOT / "data" / f"{split}.jsonl", "w", encoding="utf-8") as f:
            for row in entries:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print({k: len(v) for k, v in rows.items()})

if __name__ == "__main__":
    generate()
