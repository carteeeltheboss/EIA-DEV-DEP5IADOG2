# Agent DevOps IA

L’agent aide à diagnostiquer un échec GitHub Actions depuis Streamlit. Sélectionnez un run, un job et une étape. L’agent affiche les logs masqués, puis propose une cause, une correction et une action. Toute écriture sur GitHub demande une confirmation humaine.

**Projet EMSI · 5IADO G2**

HANFAOUI Karim et KAFIF Imane · Professeur encadrant Abderrahim LARHLIMI

[Présentation PDF](latex/presentation.pdf) · [Source LaTeX](latex/presentation.tex) · [Dataset Hugging Face](https://huggingface.co/datasets/carteeeltheboss/EIA-DEV-DEP5IADOG2) · [Modèle ML Hugging Face](https://huggingface.co/carteeeltheboss/EIA-DEV-DEP5IADOG2)

## Démarrer en démo locale

Sous Windows, double-cliquez sur **start.bat**, ou exécutez ces commandes dans PowerShell avec Python 3.11 ou 3.12.

~~~powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
~~~

Dans la barre latérale, choisissez **Démo locale** puis **Modèle ML entraîné (prêt)**. Sélectionnez un scénario, lancez le diagnostic et confirmez une action pour voir le résultat simulé. Par défaut, l’agent reconstruit le classificateur en mémoire si le fichier « baseline.json » est absent. Le parcours de démo fonctionne sans dépôt, jeton ni GPU après installation.

## Déployer avec Docker

Avec Docker et le plugin Compose, lancez le service depuis la racine du projet.

~~~powershell
docker compose up --build -d --wait
docker compose ps
~~~

Ouvrez [Streamlit sur localhost:8502](http://localhost:8502). Compose relie le port local 8502 au port 8501 du conteneur et conserve l’historique dans le volume nommé « history ». L’image inclut Streamlit, le mode ML et l’intégration GitHub. Qwen LoRA nécessite l’installation des dépendances IA et des poids dans l’environnement Python décrit plus bas.

Pour consulter les journaux et arrêter le service en conservant l’historique, utilisez ces commandes.

~~~powershell
docker compose logs agent
docker compose down
~~~

## Du run GitHub au diagnostic

~~~mermaid
flowchart LR
    user["Streamlit<br/>Dépôt et run sélectionnés"] --> source{"Source des logs"}
    source -->|GitHub réel| github["API GitHub Actions<br/>Workflow → run → job → étape"]
    source -->|Démo locale| demo["Scénario simulé"]
    github --> redact["Sélection de l'erreur<br/>et masquage"]
    demo --> redact
    redact --> model{"Modèle configuré"}
    model --> ml["Naïve Bayes<br/>Classement du log"]
    model --> qwen["Qwen LoRA<br/>Génération JSON locale"]
    ml --> result["Cause, correction,<br/>action recommandée"]
    qwen --> result
    classDef blue fill:#eaf1fc,stroke:#244a85,color:#223955
    classDef purple fill:#f3edf8,stroke:#694c87,color:#422e58
    classDef green fill:#e7f5f2,stroke:#167d72,color:#124c47
    class user,source,github,demo,redact blue
    class model,ml,qwen purple
    class result green
~~~

1. Choisissez **GitHub réel**, saisissez l’URL « https://github.com/organisation/depot » et un jeton masqué, puis cliquez sur **Tester la connexion**. Laissez le jeton vide pour lire les métadonnées accessibles d’un dépôt public.
2. Sélectionnez un workflow et un run. L’agent liste les jobs, les étapes en échec et les logs que GitHub autorise à télécharger. Si les logs d’étape sont indisponibles, essayez **Job entier**.
3. Sélectionnez une erreur et cliquez sur **Analyser avec notre IA**. Cliquez sur **Actualiser GitHub** pour recharger les données après un changement sur GitHub.

Pour les logs et les actions sur un dépôt de test, utilisez un jeton à portée fine limité au dépôt. La lecture demande **Actions: Read**. Les relances, annulations et dispatchs demandent **Actions: Write**. Les PR correctives demandent aussi **Contents: Write** et **Pull requests: Write**. L’app garde le jeton en mémoire dans la session et l’efface à la déconnexion.

## De la recommandation à l’action

~~~mermaid
flowchart LR
    advice["Diagnostic IA"] --> rules{"Action permise<br/>pour le run ?"}
    rules -->|Non| review["Revue manuelle"]
    rules -->|Oui| target["Aperçu et cible"]
    target --> confirm{"Confirmation<br/>humaine ?"}
    confirm -->|Oui| fresh["Relire l'état<br/>du run"]
    fresh --> execute["Envoyer l'action<br/>à GitHub"]
    execute --> audit["Historique local"]
    confirm -->|Non| review
    classDef blue fill:#eaf1fc,stroke:#244a85,color:#223955
    classDef amber fill:#fff0dc,stroke:#aa5d1b,color:#62350c
    classDef green fill:#e7f5f2,stroke:#167d72,color:#124c47
    class advice,rules,target,fresh blue
    class review,confirm amber
    class execute,audit green
~~~

| Action | Condition | Effet |
| --- | --- | --- |
| **RERUN** | Run terminé en échec | Relance les jobs en échec sur le commit d’origine |
| **CANCEL** | Run en attente ou en cours | Demande l’annulation du run |
| **CREATE_PR** | Dépendance Python reconnue et branche du même dépôt | Ouvre une PR qui ajoute le paquet à « requirements.txt » |
| **ROLLBACK** | Run « demo-deploy » en échec et ancien run « demo-success » | Rejoue le commit stable avec le workflow de démo et produit l’artefact « deployed-version.txt » |
| **REVIEW** | Revue manuelle | Laisse l’utilisateur examiner le cas avant d’agir |

Le workflow **DevOps Demo** fournit les scénarios **success**, **dependency**, **tests**, **deploy**, **rollback** et **slow**. Lancez **success** avant **deploy** pour tester le rejeu d’un commit stable. Utilisez **slow** pour tester l’annulation. Après la fusion d’une PR corrective, lancez un nouveau run sur la branche mise à jour.

L’historique des actions est conservé dans « history.json » sur la machine qui héberge Streamlit. Il contient le run, l’action, sa cible et son résultat. Les logs téléchargés passent par le masquage avant l’affichage et l’analyse.

## Données et modèles

![Graphique des splits du dataset et des résultats sur le test synthétique](latex/figures/baseline-results.png)

Le test synthétique contient **36 exemples**, avec **3 exemples par catégorie**. Le Naïve Bayes en classe correctement **34 sur 36 (94,4 %)**. Il confond un cas de permissions avec un cas réseau, et un cas inconnu avec un problème de ressources. Ce score décrit cet échantillon synthétique.

| Artefact | Format | Publication |
| --- | --- | --- |
| Logs synthétiques | 144 lignes d’entraînement et 36 de test en JSONL | [Dataset Hugging Face](https://huggingface.co/datasets/carteeeltheboss/EIA-DEV-DEP5IADOG2) |
| Classificateur Naïve Bayes | « baseline.json » | [Modèle ML Hugging Face](https://huggingface.co/carteeeltheboss/EIA-DEV-DEP5IADOG2) |
| Adaptateur Qwen 2.5 LoRA | Poids, configuration, tokenizer et évaluation | **À publier** dans un dépôt Hugging Face Models dédié après le fine-tuning. Ajouter ici son lien. |

### Utiliser le modèle ML publié

Téléchargez « baseline.json » depuis le dépôt du modèle et placez-le sous « model/ », ou sélectionnez le chemin du fichier dans Streamlit. Pour régénérer le dataset et le modèle, utilisez les commandes de la recette.

### Fiche modèle

| Rubrique | Détail |
| --- | --- |
| Modèle | Naïve Bayes du projet, distribué sous forme de « baseline.json », licence MIT |
| Entrée et sortie | Extrait de log CI/CD masqué en entrée. Catégorie, cause, correction et action recommandée en sortie |
| Entraînement | 144 exemples synthétiques répartis en 12 catégories. Les mots rares et discriminants reçoivent davantage de poids à l’inférence |
| Évaluation | 34/36 (94,4 %) sur le split de test. Une confusion permissions/réseau et une confusion inconnu/ressources |
| Usage prévu | Assistance au tri d’incidents et à la revue humaine des actions CI/CD |
| Limites | Échantillon synthétique et restreint. La fiabilité sur des logs de production reste à mesurer. Les cas peu spécifiques peuvent être mal classés |

[Fiche complète et fichier du modèle sur Hugging Face](https://huggingface.co/carteeeltheboss/EIA-DEV-DEP5IADOG2)

### Entraîner et configurer Qwen LoRA

Importez [Fine_Tuning_Qwen.ipynb](Fine_Tuning_Qwen.ipynb) dans Colab, activez un GPU T4 et suivez les cellules du notebook. Préparez une archive ZIP des sources du projet pour l’étape d’import. Les données synthétiques peuvent être régénérées depuis le code.

Après l’entraînement, extrayez l’adaptateur vers « model/qwen-lora/ » et installez les dépendances avec « install_ai.bat ». Dans Streamlit, choisissez **Qwen fine-tuné (LoRA)** et indiquez le dossier qui contient « adapter_config.json » et « adapter_model.safetensors ». Une température de 0 sélectionne une génération déterministe. Le premier chargement peut télécharger le modèle de base Qwen 2.5 0.5B Instruct.

## Recette de validation

| Cas | Étapes | Résultat attendu |
| --- | --- | --- |
| Démarrage Docker | Exécuter « docker compose up --build -d --wait », puis ouvrir le port 8502 | Service sain et page Streamlit accessible |
| Diagnostic ML | En mode démo, choisir **Dépendance Python** puis **Analyser avec notre IA** | Une dépendance manquante est identifiée et **CREATE_PR** est recommandé |
| Confirmation et journal | Choisir **CREATE_PR**, examiner « +pytest », confirmer et exécuter | Bouton bloqué avant confirmation, action simulée et entrée dans l’historique |
| Persistance Docker | Arrêter le service avec « docker compose down », puis le relancer | L’entrée reste visible dans l’historique |
| Reproduction du modèle | Générer les deux splits et lancer l’entraînement ci-dessous | 144 lignes train, 36 lignes test et score de 34/36 |
| Actions GitHub réelles | Depuis un dépôt de test, connecter un jeton autorisé et confirmer l’action choisie | GitHub accepte et affiche l’action sur le run ou la branche sélectionnée. Ce cas exige un jeton valide |

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe generate_dataset.py
.\.venv\Scripts\python.exe train_baseline.py
~~~

Les **11 tests** couvrent le diagnostic ML, le masquage, les confirmations, l’historique et les actions en démo ou avec des réponses simulées. Les workflows, runs, jobs, étapes et logs authentifiés ont aussi été vérifiés sur le dépôt public « encode/httpx ». Les écritures GitHub en conditions réelles restent à valider sur un dépôt de test. L’inférence Qwen reste à valider avec les poids entraînés.

## Compiler la présentation

Pour recompiler la présentation avec une distribution TeX équipée de Beamer et TikZ, ouvrez « latex/ » puis exécutez deux fois cette commande. La seconde passe remplit le sommaire et la liste des figures.

~~~powershell
pdflatex -interaction=nonstopmode -halt-on-error -file-line-error presentation.tex
~~~

[Modèle de présentation EMSI](https://github.com/carteeeltheboss/latexGeneratorFramework/blob/main/presentation_template.tex)
