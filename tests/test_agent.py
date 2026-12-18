import unittest
import base64
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from streamlit.testing.v1 import AppTest

import agent
import github_api as gh
from train_baseline import read_rows

class TestAgent(unittest.TestCase):
    def test_dataset(self):
        train, test = read_rows("train"), read_rows("test")
        self.assertEqual((len(train),len(test)), (144,36))
        self.assertFalse({r["log"] for r in train} & {r["log"] for r in test})
    def test_diagnosis(self):
        for log, category in [
            ("ModuleNotFoundError: No module named 'pytest'", "python_dependency"),
            ("npm ERR! code ETIMEDOUT", "network"),
            ("Deployment failed: health check returned HTTP 500", "deployment")]:
            self.assertEqual(agent.diagnose(log,"")["category"],category)
    def test_unknown(self):
        self.assertEqual(agent.diagnose("xyzzy zzzz","")["action"], "REVIEW")
    def test_policy(self):
        self.assertEqual(agent.allowed_actions("in_progress",None,""), ["REVIEW","CANCEL"])
        self.assertEqual(agent.allowed_actions("completed","success",""), ["REVIEW"])
        with self.assertRaises(ValueError):
            agent.check_action("RERUN", ["REVIEW","RERUN"], False)
        with self.assertRaises(ValueError):
            agent.check_action("CANCEL", ["REVIEW","RERUN"], True)
        agent.check_action("RERUN", ["REVIEW","RERUN"], True)
    def test_package(self):
        self.assertEqual(agent.missing_package("ModuleNotFoundError: No module named 'yaml'"), "PyYAML")
        self.assertIsNone(agent.missing_package("No module named 'malicious'"))
        self.assertEqual(gh.proposed_requirements("httpx\n","pytest"),"httpx\npytest\n")
        with self.assertRaises(ValueError):
            gh.proposed_requirements("pytest==8.0\n","pytest")
    def test_log_redaction(self):
        self.assertNotIn("mysecret", agent.clean_logs("API_KEY=mysecret"))
        self.assertNotIn("abc123", agent.clean_logs("Authorization: Bearer abc123"))
        self.assertNotIn("test_token_123", agent.clean_logs("log: test_token_123", "test_token_123"))
        self.assertNotIn("two words", agent.clean_logs('PASSWORD="two words"'))
    def test_rollback(self):
        log = "Deployment failed: health check returned HTTP 500"
        self.assertNotIn("ROLLBACK",agent.allowed_actions("completed","failure",log))
        self.assertIn("ROLLBACK",agent.allowed_actions("completed","failure",log,True))
    def test_api_calls(self):
        with patch("github_api.api") as api:
            gh.rerun("u/r","token",5)
            api.assert_called_with("u/r","token","POST","/actions/runs/5/rerun-failed-jobs")
            gh.cancel("u/r","token",5)
            api.assert_called_with("u/r","token","POST","/actions/runs/5/cancel")
            workflow = (agent.ROOT / gh.DEMO_PATH).read_bytes()
            api.return_value.json.side_effect = [
                {"default_branch": "main"}, {"content": base64.b64encode(workflow).decode()},
            ]
            gh.rollback("u/r","token","a"*40)
            self.assertEqual(api.call_args.args[3],"/actions/workflows/ci.yml/dispatches")

    def test_repository_url(self):
        self.assertEqual(gh.repository_name("https://github.com/Owner/repo.git/"), "Owner/repo")
        for url in ("https://other.example/u/r", "https://github.com/u/..",
                    "https://github.com/u/r?token=hidden", "https://user@github.com/u/r"):
            with self.assertRaises(ValueError):
                gh.repository_name(url)

    def test_demo_interface(self):
        with TemporaryDirectory() as folder, patch.object(agent, "HISTORY_FILE", Path(folder) / "history.json"):
            app = AppTest.from_file(str(agent.ROOT / "app.py"), default_timeout=10).run()
            control(app, "button", "Analyser avec notre IA").click().run()
            self.assertIn("CREATE_PR", [t.value for t in app.text])
            for scenario, action in (("Dépendance Python", "CREATE_PR"), ("Réseau", "RERUN"),
                                     ("Job en cours", "CANCEL"), ("Déploiement", "ROLLBACK")):
                control(app, "selectbox", "Scénario").select(scenario).run()
                control(app, "selectbox", "Choisir une action autorisée").select(action).run()
                self.assertTrue(control(app, "button", "Exécuter").disabled)
                app.checkbox[0].check().run()
                control(app, "button", "Exécuter").click().run()
                self.assertFalse(app.exception)
                self.assertEqual(app.success[0].value, "Simulation réussie")
                self.assertFalse(app.checkbox[0].value)
            self.assertEqual(len(agent.read_history()), 4)
            control(app, "selectbox", "Scénario").select("Dépendance Python").run()
            control(app, "radio", "Modèle IA").set_value("Qwen fine-tuné (LoRA)").run()
            control(app, "button", "Analyser avec notre IA").click().run()
            self.assertIn("Adaptateur LoRA introuvable", app.error[0].value)

    def test_github_interface(self):
        token = "session_only_credential"
        sha = "a" * 40
        stable_sha = "b" * 40
        run = {"id": 5, "run_number": 2, "run_attempt": 1, "workflow_id": 4, "status": "completed",
               "conclusion": "failure", "head_branch": "main", "head_sha": sha,
               "head_repository": {"full_name": "u/r"}, "name": "DevOps Demo", "path": gh.DEMO_PATH,
               "event": "workflow_dispatch", "display_title": "demo-deploy", "created_at": "2026-02-01T00:00:00Z"}
        stable = {**run, "id": 3, "run_number": 1, "head_sha": stable_sha, "conclusion": "success",
                  "created_at": "2026-01-01T00:00:00Z", "display_title": "demo-success"}
        job = {"id": 6, "name": "test", "conclusion": "failure",
               "steps": [{"number": 2, "name": "Test Python", "conclusion": "failure"}]}
        workflow = base64.b64encode((agent.ROOT / gh.DEMO_PATH).read_bytes()).decode()
        calls = []

        def request(method, url, **kwargs):
            self.assertEqual(kwargs["headers"]["Authorization"], f"Bearer {token}")
            path = url.split("/repos/u/r", 1)[1]
            if not path or path.startswith("/actions/workflows?"):
                return httpx.Response(200, json={"default_branch": "main",
                                                "workflows": [{"id": 4, "name": "DevOps Demo", "path": gh.DEMO_PATH}]})
            if path.startswith("/actions/workflows/4/runs?"):
                return httpx.Response(200, json={"workflow_runs": [stable if "status=success" in path else run]})
            if path.startswith("/actions/runs/5/attempts/1/jobs?"):
                return httpx.Response(200, json={"jobs": [job]})
            if path == "/actions/jobs/6/steps/2/logs":
                return httpx.Response(302, headers={"location": "https://logs.example/job"})
            if path in ("/actions/runs/5", "/actions/runs/3"):
                return httpx.Response(200, json=run if path.endswith("/5") else stable)
            if path.startswith("/contents/requirements.txt?"):
                return httpx.Response(200, json={"type": "file", "encoding": "base64", "sha": "blob",
                                                "content": base64.b64encode(b"httpx\n").decode()})
            if path == "/git/ref/heads/main":
                return httpx.Response(200, json={"object": {"sha": sha}})
            if path.startswith(f"/contents/{gh.DEMO_PATH}?"):
                return httpx.Response(200, json={"content": workflow})
            if method in ("POST", "PUT"):
                calls.append((path, kwargs["json"]))
                return httpx.Response(201, json={"html_url": "https://github.com/u/r/pull/1"})
            self.fail(f"Requête inattendue: {method} {path}")

        def download(url, **kwargs):
            self.assertEqual(url, "https://logs.example/job")
            self.assertNotIn("headers", kwargs)
            return httpx.Response(200, text=f"{token}\nModuleNotFoundError: No module named 'pytest'\nDeployment failed")

        with (TemporaryDirectory() as folder, patch.object(agent, "HISTORY_FILE", Path(folder) / "history.json"),
              patch("github_api.httpx.request", side_effect=request), patch("github_api.httpx.get", side_effect=download)):
            app = AppTest.from_file(str(agent.ROOT / "app.py"), default_timeout=10).run()
            control(app, "radio", "Connexion").set_value("GitHub réel").run()
            control(app, "text_input", "URL du dépôt GitHub").set_value("https://github.com/u/r")
            control(app, "text_input", "Jeton GitHub").set_value(token)
            control(app, "button", "Tester la connexion").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.code[0].value.splitlines()[0], "[REDACTED]")
            self.assertEqual(control(app, "text_input", "Jeton GitHub").proto.type, 1)
            control(app, "button", "Analyser avec notre IA").click().run()
            self.assertIn("CREATE_PR", [t.value for t in app.text])
            for action, endpoint in (("RERUN", "/actions/runs/5/rerun-failed-jobs"),
                                     ("CREATE_PR", "/pulls"), ("ROLLBACK", "/actions/workflows/ci.yml/dispatches"),
                                     ("CANCEL", "/actions/runs/5/cancel")):
                if action == "CANCEL":
                    run.update(status="in_progress", conclusion=None)
                    control(app, "button", "Actualiser GitHub").click().run()
                control(app, "selectbox", "Choisir une action autorisée").select(action).run()
                self.assertTrue(control(app, "button", "Exécuter").disabled)
                app.checkbox[0].check().run()
                control(app, "button", "Exécuter").click().run()
                self.assertFalse(app.exception)
                self.assertEqual(app.success[0].value, "Requête GitHub acceptée")
                self.assertEqual(calls[-1][0], endpoint)
            self.assertEqual(len(agent.read_history()), 4)
            self.assertNotIn(token, (Path(folder) / "history.json").read_text(encoding="utf-8"))
            control(app, "button", "Déconnecter").click().run()
            self.assertEqual(control(app, "text_input", "Jeton GitHub").value, "")


def control(app, kind, label):
    return next(widget for widget in getattr(app, kind) if widget.label == label)

if __name__ == "__main__":
    unittest.main()
