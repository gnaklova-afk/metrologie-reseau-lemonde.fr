#!/usr/bin/env python3
"""
met_to_csv.py : convertit les mesures brutes du projet MET (ping, mtr, curl)
en fichiers CSV propres, prêts pour Excel / Power BI.

Usage :
    python3 met_to_csv.py CHEMIN/vers/mesures  [DOSSIER_SORTIE]
Exemple :
    python3 met_to_csv.py mon_projet_reseau/mesures met_csv

Structure attendue :
    mesures/{eduroam,4g,5g}/{ping,mtr}_<reseau>_<HHh>.txt et curl_<reseau>_<HHh>.csv
"""
import csv
import re
import statistics
import sys
from pathlib import Path

RESEAUX = {"eduroam": "Eduroam", "4g": "4G", "5g": "5G"}
ORDRE_CRENEAUX = ["00h", "04h", "08h", "12h", "16h"]

RE_PING = re.compile(r"icmp_seq=(\d+)\s+ttl=(\d+)\s+time=([\d.]+)\s*ms")
RE_UNREACH = re.compile(r"icmp_seq=(\d+)\s+Destination Host Unreachable")
RE_TRANSMIS = re.compile(r"(\d+) packets transmitted, (\d+) received")
RE_MTR_START = re.compile(r"Start:\s*(\S+)")
RE_MTR_HOP = re.compile(
    r"^\s*(\d+)\.\|--\s+(\S+)\s+([\d.]+)%?\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)"
)


def parse_nom(path):
    """'ping_4g_16H.txt' -> ('4G', '16h')"""
    m = re.match(r"(?:ping|mtr|curl)_([a-z0-9]+)_(\d{2})[hH]", path.stem)
    if not m:
        return None, None
    return RESEAUX.get(m.group(1).lower()), m.group(2) + "h"


def lire_ping(fichier, reseau, creneau):
    rtts, recus_seq, perdus_seq = [], set(), set()
    transmis = None
    for ligne in fichier.read_text(errors="replace").splitlines():
        m = RE_PING.search(ligne)
        if m:
            seq = int(m.group(1))
            rtts.append((seq, float(m.group(3))))
            recus_seq.add(seq)
            continue
        m = RE_UNREACH.search(ligne)
        if m:
            perdus_seq.add(int(m.group(1)))
            continue
        m = RE_TRANSMIS.search(ligne)
        if m:
            transmis = int(m.group(1))
    if transmis is None:
        transmis = len(rtts) + len(perdus_seq)
    return rtts, transmis


def lire_mtr(fichier, reseau, creneau):
    lignes = fichier.read_text(errors="replace").splitlines()
    debut = ""
    for l in lignes:
        m = RE_MTR_START.search(l)
        if m:
            debut = m.group(1)
            break
    sauts = []
    for l in lignes:
        m = RE_MTR_HOP.match(l)
        if m:
            sauts.append({
                "reseau": reseau, "creneau": creneau, "debut_mtr": debut,
                "saut": int(m.group(1)), "hote": m.group(2),
                "perte_pct": float(m.group(3)), "envoyes": int(m.group(4)),
                "last_ms": float(m.group(5)), "moy_ms": float(m.group(6)),
                "best_ms": float(m.group(7)), "pire_ms": float(m.group(8)),
                "ecart_type_ms": float(m.group(9)),
                "repond": "non" if m.group(2) == "???" else "oui",
            })
    return sauts


def lire_curl(fichier, reseau, creneau):
    """Colonnes curl : namelookup;connect;appconnect;starttransfer;total (cumulés, en s)."""
    lignes = []
    texte = fichier.read_text(errors="replace").strip()
    if not texte:
        return lignes
    for i, l in enumerate(texte.splitlines(), start=1):
        champs = [c.strip() for c in l.split(";")]
        champs += [""] * (5 - len(champs))
        def f(x):
            return float(x) if x not in ("",) else 0.0
        dns, tcp_c, tls_c, ttfb_c, total = map(f, champs[:5])
        ok = ttfb_c > 0  # une requête réussie a reçu un premier octet
        ligne = {
            "reseau": reseau, "creneau": creneau, "requete": i,
            "ok": "oui" if ok else "non",
            "dns_cumule_s": dns, "connect_cumule_s": tcp_c, "tls_cumule_s": tls_c,
            "premier_octet_cumule_s": ttfb_c, "total_s": total,
            "dns_s": "", "tcp_s": "", "tls_s": "", "attente_s": "", "transfert_s": "",
        }
        if ok:
            ligne.update({
                "dns_s": round(dns, 6),
                "tcp_s": round(tcp_c - dns, 6),
                "tls_s": round(tls_c - tcp_c, 6),
                "attente_s": round(ttfb_c - tls_c, 6),
                "transfert_s": round(total - ttfb_c, 6),
            })
        lignes.append(ligne)
    return lignes


def ecrire(chemin, lignes, colonnes):
    with open(chemin, "w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig : accents OK dans Excel
        w = csv.DictWriter(f, fieldnames=colonnes, delimiter=";")
        w.writeheader()
        w.writerows(lignes)
    print(f"  {chemin}  ({len(lignes)} lignes)")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    racine = Path(sys.argv[1])
    sortie = Path(sys.argv[2] if len(sys.argv) > 2 else "met_csv")
    sortie.mkdir(parents=True, exist_ok=True)

    ping_rows, ping_res, mtr_rows, curl_rows = [], [], [], []

    for fichier in sorted(racine.rglob("*")):
        if not fichier.is_file():
            continue
        reseau, creneau = parse_nom(fichier)
        if reseau is None:
            continue
        if fichier.name.startswith("ping_"):
            rtts, transmis = lire_ping(fichier, reseau, creneau)
            for seq, rtt in rtts:
                ping_rows.append({"reseau": reseau, "creneau": creneau, "seq": seq, "rtt_ms": rtt})
            valeurs = [r for _, r in rtts]
            if valeurs:
                tri = sorted(valeurs)
                n = len(tri)
                p95 = tri[min(n - 1, int(0.95 * n))]
                gigue = (statistics.mean(abs(valeurs[i + 1] - valeurs[i]) for i in range(n - 1))
                         if n > 1 else 0.0)
                ping_res.append({
                    "reseau": reseau, "creneau": creneau, "envoyes": transmis, "recus": n,
                    "perte_pct": round(100 * (transmis - n) / transmis, 2) if transmis else "",
                    "mediane_ms": round(statistics.median(valeurs), 2),
                    "moyenne_ms": round(statistics.mean(valeurs), 2),
                    "p95_ms": round(p95, 2), "max_ms": max(valeurs),
                    "gigue_ms": round(gigue, 2),
                    "exploitable": "non" if transmis < 50 else "oui",
                })
        elif fichier.name.startswith("mtr_"):
            mtr_rows += lire_mtr(fichier, reseau, creneau)
        elif fichier.name.startswith("curl_"):
            curl_rows += lire_curl(fichier, reseau, creneau)

    cle = lambda r: (list(RESEAUX.values()).index(r["reseau"]), ORDRE_CRENEAUX.index(r["creneau"]))
    ping_rows.sort(key=lambda r: cle(r) + (r["seq"],))
    ping_res.sort(key=cle)
    mtr_rows.sort(key=lambda r: cle(r) + (r["saut"],))
    curl_rows.sort(key=lambda r: cle(r) + (r["requete"],))

    print("Fichiers écrits :")
    ecrire(sortie / "ping_rtt.csv", ping_rows, ["reseau", "creneau", "seq", "rtt_ms"])
    ecrire(sortie / "ping_resume.csv", ping_res,
           ["reseau", "creneau", "envoyes", "recus", "perte_pct", "mediane_ms", "moyenne_ms",
            "p95_ms", "max_ms", "gigue_ms", "exploitable"])
    ecrire(sortie / "mtr_sauts.csv", mtr_rows,
           ["reseau", "creneau", "debut_mtr", "saut", "hote", "repond", "perte_pct", "envoyes",
            "last_ms", "moy_ms", "best_ms", "pire_ms", "ecart_type_ms"])
    ecrire(sortie / "curl_requetes.csv", curl_rows,
           ["reseau", "creneau", "requete", "ok", "dns_cumule_s", "connect_cumule_s", "tls_cumule_s",
            "premier_octet_cumule_s", "total_s", "dns_s", "tcp_s", "tls_s", "attente_s", "transfert_s"])


if __name__ == "__main__":
    main()
