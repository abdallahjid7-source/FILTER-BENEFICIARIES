# Tri Cartes Bénéficiaires

**Outil Python d'extraction, de tri et d'audit de cartes individuelles depuis des documents PDF — à partir d'une liste de mots-clés (noms, matricules, identifiants).**

Conçu pour les opérations humanitaires, éducatives et de développement : listes de bénéficiaires d'aide alimentaire, boursiers, participants à des formations, bénéficiaires de programmes culturels, etc.

---

## 🎯 Pourquoi cet outil ?

Dans les opérations terrain, il est fréquent de recevoir des **listes de bénéficiaires imprimées sous forme de "cartes"** (5 par page, en général), empilées dans des dizaines de PDF, et de devoir en **extraire un sous-ensemble précis** (par exemple : les 240 bénéficiaires d'une zone donnée parmi 3 000).

Faire ce tri à la main prend des jours. Cet outil le fait en quelques minutes, **avec traçabilité intégrale** — ce qui est indispensable pour :

- les **rapports aux bailleurs** (UE, USAID, Banque Mondiale, agences onusiennes) ;
- les **audits internes** ;
- la **protection des données** des bénéficiaires.

---

## ✨ Fonctionnalités

| Fonctionnalité | Apport opérationnel |
|---|---|
| ✅ Correction du bug `AttributeError: 'int' object has no attribute 'lower'` | L'outil accepte désormais les mots-clés numériques (matricules, IDs) |
| 🔍 Recherche normalisée (casse, accents, espaces) | Trouve « HAÏDARA » dans un texte écrit « HAIDARA » ou « haidara » |
| 🧬 Déduplication par empreinte SHA-256 | Évite les doublons quand le même bénéficiaire apparaît dans plusieurs fichiers |
| 📊 Rapport Excel multi-feuilles | Résumé, correspondances, fréquence, **mots-clés non trouvés**, erreurs |
| 📄 Export JSON | Intégration facile dans un tableau de bord ou un pipeline |
| 📝 Journal d'audit horodaté | Traçabilité conforme aux standards des agences onusiennes |
| 🎚️ Nombre de cartes par page configurable | Supporte formats A4/A5, 3/4/5/6 cartes par page |
| 🚀 Barre de progression | Visibilité en temps réel sur l'avancement |
| 🖥️ Interface CLI complète | Reproductibilité, automatisation, intégration CI/CD |
| 📓 Notebook Jupyter inclus | Pour les équipes qui préfèrent travailler dans Colab |

---

## 📦 Installation

```bash
git clone https://github.com/abdallahjid7-source/tri-cartes-beneficiaires.git
cd tri-cartes-beneficiaires
pip install -r requirements.txt
```

Python 3.9+ requis.

---

## 🚀 Utilisation rapide

### En ligne de commande

```bash
python tri_cartes.py \
    --pdfs LISTES_CARTES \
    --mots noms_imagesA5GAO.xlsx \
    --sortie sortie \
    --operateur "A. HAIDARA"
```

### Options disponibles

```
--pdfs                 Dossier contenant les PDF à analyser (obligatoire)
--mots                 Fichier Excel (.xlsx) ou CSV des mots-clés (obligatoire)
--sortie               Dossier de sortie (défaut : ./sortie)
--nom-sortie           Préfixe du PDF de sortie (défaut : cartes_triees)
--colonne              Nom de la colonne des mots-clés (défaut : mot_cle)
--cartes-par-page      Nombre de cartes par page (défaut : 5)
--dpi                  Résolution des cartes extraites (défaut : 300)
--operateur            Nom de l'opérateur pour l'audit
-v, --verbeux          Journalisation détaillée
```

### Depuis Python / Jupyter

```python
from pathlib import Path
from tri_cartes import executer_tri

rapport = executer_tri(
    dossier_pdfs=Path("LISTES_CARTES"),
    fichier_mots_cles=Path("noms.xlsx"),
    dossier_sortie=Path("sortie"),
    operateur="A. HAIDARA",
)

print(f"{rapport.nb_correspondances} cartes extraites.")
```

---

## 📂 Fichiers produits

Pour chaque exécution, l'outil génère dans le dossier de sortie :

```
sortie/
├── cartes_triees_20261126_124530.pdf     ← Le PDF des cartes extraites
├── rapport_20261126_124530.xlsx          ← Rapport Excel multi-feuilles
├── rapport_20261126_124530.json          ← Rapport JSON (pour tableaux de bord)
└── audit_20261126_124530.log             ← Journal d'audit complet
```

### Contenu du rapport Excel

| Feuille | Contenu |
|---|---|
| **Résumé** | Indicateurs clés de l'exécution |
| **Correspondances** | Détail de chaque carte extraite (fichier, page, mots-clés) |
| **Fréquence mots-clés** | Classement des mots-clés par nombre d'occurrences |
| **Non trouvés** | ⚠️ Mots-clés sans correspondance — permet de détecter les erreurs de saisie |
| **Erreurs** | Fichiers ou pages qui ont posé problème |

---

## 🔐 Protection des données

- Les **extraits de texte** dans le rapport sont **tronqués à 80 caractères** pour limiter l'exposition.
- Les **empreintes de contenu** (SHA-256) sont stockées sur 16 caractères seulement.
- Le **journal d'audit** trace qui a exécuté quoi et quand, mais ne conserve pas les données personnelles brutes.
- Aucune donnée n'est transmise en dehors de la machine de l'opérateur.

---

## 📁 Format du fichier de mots-clés

Un fichier Excel ou CSV avec une colonne nommée `mot_cle` (configurable via `--colonne`) :

| mot_cle |
|---|
| HAIDARA Abdoulaye |
| 2024-A5GAO-0147 |
| TRAORE Fatoumata |
| ... |

L'outil accepte indifféremment des noms, des matricules numériques, des identifiants alphanumériques, etc.

---

## 🧪 Tests

```bash
pytest tests/
```

---

## 📚 Cas d'usage réels

- **Programmes de l'UNESCO** : extraction des participants d'une formation donnée parmi des listes consolidées régionales.
- **PAM / WFP** : tri des bénéficiaires d'une distribution dans une zone spécifique.
- **ANPE / Ministères** : extraction d'une cohorte depuis des listes nationales de stagiaires.
- **Opérateurs électoraux** : tri de listes de délégués par bureau de vote.

---

## 👤 Auteur

**Abdoulaye HAIDARA**
Gérant, Samtech — Bamako, Mali
🌐 [samtech223.com](https://samtech223.com)
📧 abdallah.jid7@gmail.com
💼 [LinkedIn](https://www.linkedin.com/company/112344098)

Samtech est spécialisée en :
- plateformes LMS (Moodle),
- création de sites web et applications métier,
- formation en pédagogie numérique,
- analyse de données et tableaux de bord décisionnels.

---

## 📜 Licence

MIT — voir [LICENSE](LICENSE).

---

## 🤝 Contribution

Les propositions d'amélioration sont bienvenues via les *issues* et *pull requests*.
