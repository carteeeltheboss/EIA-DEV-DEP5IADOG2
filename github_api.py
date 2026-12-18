"""Quelques appels REST GitHub, uniquement sur le dépôt configuré."""
import base64
import re
import uuid
import httpx
from pathlib import Path
from urllib.parse import quote, urlsplit

REPO_NAME = r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+"
DEMO_PATH = ".github/workflows/ci.yml"


def repository_name(url):
    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        raise ValueError("Utilisez une URL https://github.com/organisation/depot.") from None
    repo = parsed.path.rstrip("/").removeprefix("/").removesuffix(".git")
    if (parsed.scheme != "https" or parsed.netloc.lower() != "github.com"
            or parsed.query or parsed.fragment or not valid_repo(repo)):
        raise ValueError("Utilisez une URL https://github.com/organisation/depot.")
    return repo


def valid_repo(repo):
    return bool(re.fullmatch(REPO_NAME, repo)) and repo.split("/")[1] not in (".", "..")

def api(repo, token, method, path, data=None):
    if not valid_repo(repo):
        raise ValueError("Nom de dépôt GitHub invalide.")
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        if not re.fullmatch(r"[A-Za-z0-9_]+", token):
            raise ValueError("Format de jeton GitHub invalide.")
        headers["Authorization"] = f"Bearer {token}"
    try:
        response = httpx.request(method, f"https://api.github.com/repos/{repo}{path}",
                                 headers=headers, json=data, timeout=20, follow_redirects=False)
    except httpx.RequestError:
        raise ValueError("GitHub est inaccessible. Vérifiez votre connexion réseau.") from None
    code = response.status_code
    if code == 403 and response.headers.get("x-ratelimit-remaining") == "0":
        raise ValueError("GitHub HTTP 403 — limite d’appels atteinte. Réessayez plus tard.")
    if code >= 300 and not (code == 302 and path.endswith("/logs")):
        details = {
            301: "Dépôt déplacé. Utilisez son URL actuelle.",
            401: "Jeton invalide, expiré ou révoqué.",
            403: "Accès refusé. Vérifiez les droits du jeton et la politique du dépôt.",
            404: "Ressource introuvable ou inaccessible. Vérifiez le dépôt et les droits du jeton.",
            409: "Conflit avec l’état actuel. Actualisez les données.",
            410: "Cette ressource n’est plus disponible.",
            422: "GitHub a refusé cette opération pour la cible sélectionnée.",
            429: "Limite d’appels atteinte. Réessayez plus tard.",
        }
        raise ValueError(f"GitHub HTTP {code} — {details.get(code, 'Réessayez plus tard.')}")
    return response


def list_items(repo, token, path, field):
    items = []
    page = 1
    while True:
        response = api(repo, token, "GET", f"{path}?per_page=100&page={page}")
        items.extend(response.json()[field])
        if "next" not in response.links:
            return items
        page += 1


def workflows(repo, token):
    return list_items(repo, token, "/actions/workflows", "workflows")


def runs(repo, token, workflow_id, page=1):
    path = f"/actions/workflows/{int(workflow_id)}/runs?per_page=30&page={int(page)}"
    response = api(repo, token, "GET", path)
    return response.json()["workflow_runs"], "next" in response.links


def jobs(repo, token, run_id, attempt=1):
    path = f"/actions/runs/{int(run_id)}/attempts/{int(attempt)}/jobs"
    return list_items(repo, token, path, "jobs")


def stable_runs(repo, token, workflow_id, created_at):
    before = quote(created_at, safe="")
    path = (f"/actions/workflows/{int(workflow_id)}/runs"
            f"?status=success&event=workflow_dispatch&created=%3C{before}&per_page=100")
    candidates = api(repo, token, "GET", path).json()["workflow_runs"]
    return [item for item in candidates if is_demo_run(item, "success")
            and re.fullmatch(r"[a-f0-9]{40}", item.get("head_sha", ""))]


def is_demo_run(run, scenario):
    return (run.get("path", "").split("@")[0] == DEMO_PATH and run.get("name") == "DevOps Demo"
            and run.get("event") == "workflow_dispatch" and run.get("display_title") == f"demo-{scenario}")


def job_logs(repo, token, job_id, step_number=None):
    path = f"/actions/jobs/{int(job_id)}"
    if step_number is not None:
        path += f"/steps/{int(step_number)}"
    response = api(repo, token, "GET", path + "/logs")
    if response.status_code == 302:
        url = response.headers.get("location", "")
        # Le lien signé ne reçoit jamais le jeton.
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
            raise ValueError("Lien de logs non sécurisé.")
        try:
            response = httpx.get(url, timeout=30, follow_redirects=False)
        except httpx.RequestError:
            raise ValueError("Le téléchargement des logs a échoué. Réessayez.") from None
        if not response.is_success:
            raise ValueError(f"Téléchargement des logs impossible (HTTP {response.status_code}).")
    return response.text

def rerun(repo, token, run_id):
    api(repo, token, "POST", f"/actions/runs/{int(run_id)}/rerun-failed-jobs")

def cancel(repo, token, run_id):
    api(repo, token, "POST", f"/actions/runs/{int(run_id)}/cancel")

def pr_preview(repo, token, run):
    branch = run.get("head_branch")
    head_repo = (run.get("head_repository") or {}).get("full_name", "")
    if not branch or head_repo.lower() != repo.lower():
        raise ValueError("Les PR automatiques sont limitées à votre propre dépôt.")
    ref = quote(run["head_sha"], safe="")
    file = api(repo, token, "GET", f"/contents/requirements.txt?ref={ref}").json()
    if not isinstance(file, dict) or file.get("type") != "file" or file.get("encoding") != "base64":
        raise ValueError("requirements.txt doit être un fichier texte lisible.")
    old = base64.b64decode(file["content"]).decode()
    return old, file["sha"]

def proposed_requirements(old, package):
    if any(re.split(r"[<>=!~;\[ ]", line.strip())[0].lower() == package.lower()
           for line in old.splitlines() if line.strip()):
        raise ValueError("Ce paquet est déjà présent: correction manuelle nécessaire.")
    return old + ("\n" if old and not old.endswith("\n") else "") + package + "\n"

def create_pr(repo, token, run, package, preview):
    old, sha = pr_preview(repo, token, run)
    new = proposed_requirements(old, package)
    if new != preview:
        raise ValueError("Le contenu a changé depuis l'approbation.")
    branch = "agent-fix-" + uuid.uuid4().hex[:8]
    base = run["head_branch"]
    base_ref = api(repo, token, "GET", f"/git/ref/heads/{quote(base)}").json()
    if base_ref["object"]["sha"] != run["head_sha"]:
        raise ValueError("La branche a avancé depuis l’échec. Sélectionnez un run du commit actuel.")
    try:
        api(repo, token, "POST", "/git/refs", {"ref":f"refs/heads/{branch}", "sha":run["head_sha"]})
        api(repo, token, "PUT", "/contents/requirements.txt", {
            "message":f"Add missing dependency {package}", "content":base64.b64encode(new.encode()).decode(),
            "sha":sha, "branch":branch})
        result = api(repo, token, "POST", "/pulls", {"title":f"Fix missing dependency: {package}",
            "head":branch, "base":base, "body":"Correction proposée par l'agent DevOps et approuvée par un utilisateur."})
    except ValueError as error:
        raise ValueError(f"{error} Vérifiez la branche {branch} et ses PR avant de réessayer.") from None
    return result.json()["html_url"]

def rollback(repo, token, sha):
    if not re.fullmatch(r"[a-f0-9]{40}", sha):
        raise ValueError("Commit de rollback invalide.")
    default_branch = api(repo, token, "GET", "").json()["default_branch"]
    # Vérifier le workflow avant le rejeu de démonstration.
    path = f"/contents/{DEMO_PATH}?ref={quote(default_branch, safe='')}"
    file = api(repo, token, "GET", path).json()
    local = (Path(__file__).parent / DEMO_PATH).read_text(encoding="utf-8")
    content = base64.b64decode(file.get("content", "")).decode().replace("\r\n", "\n")
    if content != local:
        raise ValueError("Le workflow du dépôt diffère du workflow de démonstration fourni.")
    api(repo, token, "POST", "/actions/workflows/ci.yml/dispatches",
        {"ref": default_branch, "inputs":{"scenario":"rollback", "rollback_ref":sha}})
