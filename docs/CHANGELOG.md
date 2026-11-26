# Journal des modifications

## [1.0.0] — 2026-11-26

### Version initiale — refonte complète du script de tri de cartes

**Correction du bug critique**
- 🐛 Le script original plantait avec `AttributeError: 'int' object has no attribute 'lower'` dès qu'un identifiant numérique figurait dans la liste des mots-clés. Les mots-clés sont désormais systématiquement convertis en chaîne de caractères avant toute comparaison.

**Robustesse de la recherche**
- Recherche insensible à la **casse**, aux **accents** et aux **espaces multiples** (normalisation Unicode NFKD).
- **Déduplication automatique** via empreinte SHA-256 du contenu visuel de chaque carte.
- Gestion des **erreurs par fichier** sans interrompre le traitement global.

**Traçabilité et audit**
- **Journal horodaté** pour chaque exécution, conforme aux exigences des bailleurs internationaux.
- **Rapport Excel multi-feuilles** : résumé, correspondances détaillées, fréquence des mots-clés, mots-clés sans correspondance (contrôle qualité), erreurs rencontrées.
- **Export JSON** pour intégration dans des tableaux de bord ou pipelines automatisés.
- Enregistrement explicite du nom de l'opérateur.

**Protection des données**
- Extraits de texte **tronqués à 80 caractères** dans les rapports d'audit.
- Empreintes de contenu raccourcies pour limiter la traçabilité inverse.
- Aucune transmission réseau — exécution 100 % locale.

**Ergonomie**
- **Interface en ligne de commande** complète (`argparse`) avec documentation intégrée.
- **Barre de progression** `tqdm`.
- **Notebook Jupyter** complémentaire pour les utilisateurs Colab.
- Nombre de cartes par page **configurable** (formats A4/A5, 3/4/5/6 cartes).
- Fichier de mots-clés accepté en **Excel** ou **CSV**.

**Qualité du code**
- Typage statique Python 3.9+ (`list[str]`, `dict[str, int]`, etc.).
- Structure modulaire : modèles de données en `dataclass`, fonctions pures isolées.
- Suite de **tests unitaires** (`pytest`).
- Documentation `README.md` orientée opérations terrain.
- Fichier `.gitignore` filtrant les listes de bénéficiaires et les fichiers générés, pour éviter toute fuite accidentelle.
