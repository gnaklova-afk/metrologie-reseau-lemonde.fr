# Métrologie réseau : performances d'accès à lemonde.fr

Projet de métrologie des réseaux réalisé à l'INSA Lyon (département Télécommunications, Services & Usages, 3TC).

L'objectif est de comparer le chemin et les performances d'accès à **lemonde.fr** (servi par le CDN Fastly) depuis trois réseaux d'accès : **Eduroam** (Wi-Fi du campus, adossé à RENATER), **4G** et **5G** (partage de connexion d'un smartphone, Free Mobile).

## Méthode

Les mesures ont été faites depuis un même ordinateur portable, sur 5 créneaux horaires nominaux (00h, 04h, 08h, 12h, 16h), du 21 au 23 octobre 2026, avec un seul passage par créneau.

| Outil | Rôle | Paramètres |
|---|---|---|
| `ping` | distribution des RTT, pertes, gigue | 500 paquets ICMP, un toutes les 2 s |
| `mtr` | cartographie du chemin et latence saut par saut | 50 cycles |
| `curl` | temps applicatifs HTTPS (DNS, TCP, TLS, premier octet, transfert) | environ 40 requêtes par créneau |

## Résultats principaux

- **Le réseau d'accès domine les performances.** En journée, Eduroam donne une latence médiane d'environ 15 ms avec presque aucune perte. Les accès mobiles sont autour de 50 ms (4G : 51,2 ms, 5G : 49,1 ms).
- **Le délai se forme tôt sur mobile.** Avec `mtr`, l'essentiel du délai final apparaît dès la liaison radio et le cœur de réseau mobile, avant toute sortie vers Internet.
- **La 5G n'améliore pas la médiane** par rapport à la 4G, mais elle réduit la queue de distribution, les pertes (0,25 % contre 0,88 %) et la gigue.
- **Temps HTTPS** (créneaux 08h et 12h, médianes) : environ 0,20 s en Eduroam contre 0,72 s en 4G et 0,67 s en 5G.
- **Dégradation d'Eduroam la nuit** : elle apparaît dès le premier saut. Le créneau de 00h a été mesuré depuis une résidence et non depuis le département, donc les effets du lieu et de l'heure sont confondus. On ne peut pas conclure à une congestion du réseau de transit.

## Analyse complémentaire (Python et tableur)

Après le rapport, j'ai automatisé le traitement des mesures brutes et refait l'analyse dans un tableur.

1. `scripts/met_to_csv.py` lit tous les fichiers bruts (ping, mtr, curl) et produit 4 CSV propres.
2. `analyse/analyse_met.xlsx` contient des tableaux croisés dynamiques : médianes et pertes par réseau et par créneau, et décomposition d'une requête HTTPS en 5 phases.

Le graphique empilé montre que, sur mobile, le **transfert** représente environ 58 à 61 % du temps total d'une requête, contre environ 37 % sur Eduroam. Ces chiffres sont des **moyennes** (le rapport donne des médianes) calculées sur les requêtes réussies.

## Contenu du dépôt

```
.
├── README.md
├── rapport/             rapport complet (PDF)
├── donnees_brutes/      sorties ping, mtr et curl, par réseau
├── scripts/             met_to_csv.py
├── donnees_csv/         ping_resume, ping_rtt, mtr_sauts, curl_requetes
└── analyse/             classeur .xlsx et captures des graphiques
```

## Utiliser le script

Python 3 suffit (aucune bibliothèque externe) :

```bash
python3 scripts/met_to_csv.py donnees_brutes donnees_csv
```

## Limites

- Un seul passage par créneau et des mesures étalées sur trois jours : les comparaisons temporelles sont indicatives.
- Le ping 5G de 12h est incomplet (2 paquets) et il n'y a pas de mtr Eduroam à 04h.
- Les requêtes `curl` mobiles de 00h, 04h et 16h ont toutes échoué immédiatement et sont exclues de l'analyse.
- Le lieu de mesure d'Eduroam diffère entre la nuit et le jour.

## Pistes d'amélioration

Répéter les campagnes sur plusieurs jours, refaire les `curl` mobiles invalides et mesurer le débit avec `iperf` pour séparer l'effet de la latence de celui du débit.

## Auteur

Sabankou Valentin GNAMKOULAMBA, étudiant en 3e année, INSA Lyon (TC).
