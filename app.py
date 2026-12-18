import hashlib
import re
from pathlib import Path

import streamlit as st

import github_api as github
from agent import (ROOT, FAILURES, allowed_actions, audit, check_action, clean_logs,
                   diagnose, load_qwen, missing_package, read_history)

DEMO = "Démo locale"
LIVE = "GitHub réel"
QWEN = "Qwen fine-tuné (LoRA)"
SCENARIOS = {
    "Dépendance Python": ("Test Python", "ModuleNotFoundError: No module named 'pytest'", "completed", "failure"),
    "Test cassé": ("Tests", "AssertionError: assert 4 == 5", "completed", "failure"),
    "Réseau": ("Install", "npm ERR! code ETIMEDOUT", "completed", "failure"),
    "Déploiement": ("Deploy demo", "Deployment failed: health check returned HTTP 500", "completed", "failure"),
    "Job en cours": ("Build", "", "in_progress", None),
    "Pipeline réussie": ("Tests", "All tests passed", "completed", "success"),
}

st.set_page_config(page_title="Agent DevOps", page_icon="🛠️", layout="wide")
st.title("Agent DevOps IA")


@st.cache_resource(show_spinner=False)
def qwen_model(path):
    return load_qwen(path)


def forget_connection():
    for key in ("repository", "github_data", "diagnostic"):
        st.session_state.pop(key, None)
    st.session_state["connection_revision"] = st.session_state.get("connection_revision", 0) + 1


def disconnect():
    forget_connection()
    st.session_state["github_token"] = ""


def github_connection():
    url = st.sidebar.text_input("URL du dépôt GitHub", placeholder="https://github.com/organisation/depot",
                                key="github_url", on_change=forget_connection)
    token = st.sidebar.text_input("Jeton GitHub", type="password", key="github_token",
                                  on_change=forget_connection).strip()
    st.sidebar.caption("Le jeton reste en mémoire dans cette session. Laissez vide pour lire un dépôt public.")
    if st.sidebar.button("Tester la connexion"):
        forget_connection()
        try:
            repo = github.repository_name(url)
            github.api(repo, token, "GET", "")
            available = github.workflows(repo, token)
        except ValueError as error:
            st.sidebar.error(clean_logs(str(error), token))
        else:
            st.session_state["repository"] = repo
            st.session_state["github_data"] = {("workflows",): available}
    repo = st.session_state.get("repository")
    if repo:
        st.sidebar.success(f"Connecté à {clean_logs(repo, token)}")
        st.sidebar.button("Déconnecter", on_click=disconnect)
        if st.sidebar.button("Actualiser GitHub"):
            st.session_state.pop("github_data", None)
    else:
        st.info("Saisissez l’URL du dépôt dans la barre latérale, puis testez la connexion.")
    return repo, token


def github_data(fetch, *args):
    # Le cache appartient à la session, pas aux autres utilisateurs.
    cache = st.session_state.setdefault("github_data", {})
    key = (fetch.__name__, *args[2:])
    if key not in cache:
        cache[key] = fetch(*args)
    return cache[key]


def choose_run(repo, token):
    workflows = github_data(github.workflows, repo, token)
    if not workflows:
        st.info("Aucun workflow GitHub Actions dans ce dépôt.")
        return None
    workflow = st.selectbox("Workflow", workflows, key=f"workflow-{repo}",
                            format_func=lambda w: clean_logs(f"{w['name']} — {w['path']}", token))
    page_key = f"page-{repo}-{workflow['id']}"
    page = st.session_state.get(page_key, 1)
    runs, more = github_data(github.runs, repo, token, workflow["id"], page)
    left, right, _ = st.columns([1, 1, 4])
    left.button("Page précédente", disabled=page == 1, key=f"previous-{page_key}",
                on_click=st.session_state.update, args=({page_key: page - 1},))
    right.button("Page suivante", disabled=not more, key=f"next-{page_key}",
                 on_click=st.session_state.update, args=({page_key: page + 1},))
    if not runs:
        st.info("Aucun run sur cette page.")
        return None
    return st.selectbox(
        "Run GitHub Actions", runs, key=f"run-{repo}-{workflow['id']}-{page}",
        format_func=lambda r: clean_logs(f"#{r['run_number']} · tentative {r.get('run_attempt', 1)}"
                                         f" — {r.get('head_branch') or '—'} — {r['conclusion'] or r['status']}", token),
    )


def safe_job_logs(repo, token, job_id, number):
    return clean_logs(github.job_logs(repo, token, job_id, number), token)[-12000:]


def select_failure(repo, token, run):
    try:
        jobs = github_data(github.jobs, repo, token, run["id"], run.get("run_attempt", 1))
    except ValueError as error:
        st.warning(f"Jobs indisponibles. {clean_logs(str(error), token)}")
        return None, None, "", ""
    if jobs:
        st.dataframe([{"Job": clean_logs(job["name"], token), "État": job["conclusion"] or job["status"]}
                      for job in jobs], hide_index=True)
    failed = [job for job in jobs if job.get("conclusion") in FAILURES]
    if not failed:
        if run["conclusion"] in FAILURES:
            st.info("GitHub ne signale aucun job en échec pour cette tentative.")
        return None, None, "", ""
    job = st.selectbox("Job en échec", failed, key=f"job-{repo}-{run['id']}-{run.get('run_attempt', 1)}",
                       format_func=lambda j: clean_logs(j["name"], token))
    steps = {s["number"]: s["name"] for s in job.get("steps", []) if s.get("conclusion") in FAILURES}
    number = st.selectbox("Étape en échec", [*steps, None], key=f"step-{repo}-{job['id']}",
                          format_func=lambda n: clean_logs(steps[n], token) if n is not None else "Job entier")
    step = clean_logs(steps.get(number, job["name"]), token)
    log = ""
    try:
        log = github_data(safe_job_logs, repo, token, job["id"], number)
    except ValueError as error:
        st.warning(f"Logs indisponibles. {clean_logs(str(error), token)}")
        if number is not None:
            st.caption("Sélectionnez « Job entier » pour consulter les logs complets du job.")
    if not log:
        st.info("Aucun log disponible pour cette sélection.")
    return job["id"], number, step, log


def select_error(log, target):
    # Donner un peu de contexte autour de chaque erreur.
    lines = log.splitlines()
    errors = [i for i, line in enumerate(lines)
              if re.search(r"error|exception|failed|fatal|assertion|traceback", line, re.I)]
    if not errors:
        return log
    selected = st.selectbox("Erreur à analyser", [None, *errors[-40:]], key=f"error-{target}",
                            format_func=lambda i: "Tout l’extrait" if i is None else lines[i][:180])
    return log if selected is None else "\n".join(lines[max(0, selected - 8):selected + 9])


def show_diagnosis(log, step, target, model_name, path, temperature, max_tokens, token):
    key = (target, model_name, str(path), temperature, max_tokens, log)
    if st.button("Analyser avec notre IA", type="primary"):
        st.session_state.pop("diagnostic", None)
        try:
            with st.spinner("Analyse en cours…"):
                path = ROOT / path.expanduser()
                qwen = qwen_model(str(path)) if model_name == QWEN else None
                result = diagnose(log, step, qwen, path, temperature, max_tokens)
            st.session_state["diagnostic"] = (key, {k: clean_logs(v, token) for k, v in result.items()})
        except ImportError:
            st.error("Dépendances Qwen manquantes. Installez-les avec install_ai.bat.")
        except Exception as error:
            st.error(f"Analyse impossible. {clean_logs(str(error), token)[:400]}")
    saved = st.session_state.get("diagnostic")
    if saved and saved[0] == key:
        result = saved[1]
        st.subheader("Diagnostic IA")
        for label, field in (("Cause", "cause"), ("Correction proposée", "solution"),
                             ("Action recommandée", "action")):
            st.markdown(f"**{label}**")
            st.text(result[field])


def execute_action(repo, token, run, action, approved, log, preview, stable):
    demo_rollback = github.is_demo_run(run, "deploy") if repo else True
    check_action(action, allowed_actions(run["status"], run["conclusion"], log, demo_rollback), approved)
    if not repo:
        return None
    if not token or st.session_state.get("repository") != repo:
        raise ValueError("Testez la connexion avec un jeton autorisé.")
    fresh = github.api(repo, token, "GET", f"/actions/runs/{int(run['id'])}").json()
    if any(fresh.get(key) != run.get(key) for key in ("head_sha", "run_attempt", "head_branch")):
        raise ValueError("La tentative ou le commit a changé. Actualisez et confirmez à nouveau.")
    allowed = allowed_actions(fresh["status"], fresh["conclusion"], log, github.is_demo_run(fresh, "deploy"))
    check_action(action, allowed, approved)
    if action == "RERUN":
        github.rerun(repo, token, run["id"])
    elif action == "CANCEL":
        github.cancel(repo, token, run["id"])
    elif action == "CREATE_PR":
        return github.create_pr(repo, token, fresh, missing_package(log), preview)
    elif action == "ROLLBACK":
        confirmed = github.api(repo, token, "GET", f"/actions/runs/{int(stable['id'])}").json()
        if (confirmed["conclusion"] != "success" or confirmed["head_sha"] != stable["head_sha"]
                or confirmed["created_at"] >= fresh["created_at"] or not github.is_demo_run(confirmed, "success")):
            raise ValueError("Le run de référence ne correspond plus au rejeu approuvé.")
        github.rollback(repo, token, stable["head_sha"])
    return None


def show_actions(repo, token, run, log, target):
    st.subheader("Actions")
    demo_rollback = github.is_demo_run(run, "deploy") if repo else True
    allowed = allowed_actions(run["status"], run["conclusion"], log, demo_rollback)
    if repo and not token:
        st.info("Connectez un jeton autorisé pour exécuter une action GitHub.")
        return
    action = st.selectbox("Choisir une action autorisée", allowed, key=f"action-{target}")
    if action == "REVIEW":
        return
    st.text(f"Cible · {clean_logs(repo or DEMO, token)} · {run['id']}")
    preview = stable = None
    try:
        if action == "CREATE_PR":
            package = missing_package(log)
            old = github.pr_preview(repo, token, run)[0] if repo else "# Dépendances de démo\n"
            preview = github.proposed_requirements(old, package)
            if repo:
                branch = clean_logs(run["head_branch"], token)
                st.text(f"Branche cible · {branch} · commit {run['head_sha'][:12]}")
            st.caption("Ajout proposé à requirements.txt")
            st.code(f"+{package}", language="diff")
        elif action == "ROLLBACK":
            st.info("Le rollback de démonstration rejoue un commit stable et produit un artefact.")
            if repo:
                candidates = github_data(github.stable_runs, repo, token, run["workflow_id"], run["created_at"])
                if not candidates:
                    st.warning("Lancez le scénario success avant le scénario deploy pour disposer d’un run stable.")
                else:
                    stable = st.selectbox("Version stable", candidates, key=f"stable-{target}",
                                          format_func=lambda r: f"{r['head_sha'][:12]} — run #{r['run_number']}")
            else:
                stable = {"id": "demo-stable", "head_sha": "demo-stable"}
                st.text("Version stable · demo-stable")
    except ValueError as error:
        st.warning(clean_logs(str(error), token))
    ready = (action != "CREATE_PR" or preview is not None) and (action != "ROLLBACK" or stable is not None)
    if not ready:
        return

    # La confirmation vaut pour une seule exécution et une seule cible.
    approval = "approve-" + fingerprint(target, action, preview, stable and stable["id"], stable and stable["head_sha"])
    approved = st.checkbox("Je valide cette action et sa cible.", key=approval)
    if st.button("Exécuter", disabled=not approved, key=f"execute-{approval}") and approved:
        st.session_state["reset_approval"] = approval
        try:
            url = execute_action(repo, token, run, action, approved, log, preview, stable)
        except Exception as error:
            outcome = "Erreur"
            message = clean_logs(str(error), token)[:500]
            url = None
        else:
            outcome = "Requête GitHub acceptée" if repo else "Simulation réussie"
            message = outcome
            if url and (token in url or not re.fullmatch(rf"https://github\.com/{re.escape(repo)}/pull/\d+", url, re.I)):
                url = None
        finally:
            st.session_state.pop("github_data", None)
        recorded = True
        try:
            detail = stable["head_sha"] if stable else (missing_package(log) if preview else "")
            audit(LIVE if repo else DEMO, repo or "local", run["id"], action, outcome, token, detail)
        except (OSError, ValueError):
            recorded = False
        st.session_state["action_feedback"] = (outcome, message, url, recorded)
        st.rerun()


def fingerprint(*values):
    return hashlib.sha256(repr(values).encode()).hexdigest()[:24]


def main():
    reset = st.session_state.pop("reset_approval", None)
    if reset:
        st.session_state[reset] = False
    feedback = st.session_state.pop("action_feedback", None)
    if feedback:
        outcome, message, url, recorded = feedback
        (st.error if outcome == "Erreur" else st.success)(message)
        if url:
            st.link_button("Ouvrir la PR créée", url)
        if not recorded:
            st.warning("L’historique local est inaccessible. Vérifiez le résultat affiché avant de réessayer.")
    mode = st.sidebar.radio("Connexion", [DEMO, LIVE], on_change=disconnect)
    repo, token = github_connection() if mode == LIVE else (None, "")
    model_name = st.sidebar.radio("Modèle IA", ["Modèle ML entraîné (prêt)", QWEN])
    default_path = "model/qwen-lora" if model_name == QWEN else "model/baseline.json"
    path = st.sidebar.text_input("Chemin du modèle", value=default_path, key=f"model-path-{model_name}")
    path = Path(path.strip() or default_path)
    generative = model_name == QWEN
    temperature = st.sidebar.slider("Température", 0.0, 2.0, 0.0, 0.05, disabled=not generative)
    max_tokens = st.sidebar.number_input("Nombre maximal de tokens", 32, 2048, 200, disabled=not generative)
    if not generative:
        st.sidebar.caption("Le classificateur ML utilise uniquement le chemin du modèle.")

    job_id = number = None
    if mode == DEMO:
        scenario = st.selectbox("Scénario", list(SCENARIOS))
        step, log, status, conclusion = SCENARIOS[scenario]
        run = {"id": scenario, "status": status, "conclusion": conclusion}
        st.info("Mode simulation locale.")
    elif repo:
        try:
            run = choose_run(repo, token)
        except ValueError as error:
            st.error(clean_logs(str(error), token))
            return
        if run is None:
            return
        job_id, number, step, log = select_failure(repo, token, run)
    else:
        return

    a, b, c = st.columns(3)
    a.metric("Run", str(run["id"]))
    b.metric("État", run["conclusion"] or run["status"])
    c.metric("Étape", step or "—")
    target = fingerprint(st.session_state.get("connection_revision"), repo, run["id"],
                         run.get("run_attempt"), run.get("head_sha"),
                         run["status"], run["conclusion"], job_id, number, log)
    if log:
        with st.expander("Logs · 12 000 derniers caractères", expanded=True):
            st.code(log, language="text")
        if run["conclusion"] in FAILURES or job_id is not None:
            log = select_error(log, target)
            target = fingerprint(target, log)
            show_diagnosis(log, step, target, model_name, path, temperature, max_tokens, token)
    show_actions(repo, token, run, log, target)


main()
st.subheader("Historique")
try:
    history = read_history()
except (OSError, ValueError):
    st.warning("L’historique local est illisible.")
else:
    if history:
        token = st.session_state.get("github_token", "").strip()
        st.dataframe([{k: clean_logs(v, token) if isinstance(v, str) else v for k, v in row.items()}
                      for row in reversed(history)], hide_index=True)
    else:
        st.caption("Aucune action enregistrée.")
