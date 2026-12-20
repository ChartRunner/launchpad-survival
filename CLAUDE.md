# launchpad-survival: Regeln für Agenten

Stand: 20.12.2026. Studie: wie viele Pools je Solana-Launchpad nach 1, 7 und 30 Tagen noch leben (launchpad-survival-ashy.vercel.app). Python ohne Abhängigkeiten. Die ChartRunner-App liest `data/latest.json` hinter dem Schalter `launch_survival`.

Teil von ChartRunner (gamifiziertes Trading auf Solana, app.chartrunner.xyz). Für alles, was die App betrifft, gelten
die Regeln im privaten App-Repo; bei Widerspruch gilt die App.

## Arbeitsweise

- Branch von `main`, PR nach `main`. Nie direkt auf `main` pushen. **Julian** (`ssjjul3`) reviewt und merged.
- Prüfen: `python3 -m unittest discover -s tests`. Täglicher Datenlauf in `.github/workflows/collect.yml` (committet als Bot direkt auf `main`), Geheimnis-Scan in `scan.yml`.
- Keinen Test abschalten oder abschwächen, damit CI grün wird. Neue Abhängigkeiten nur nach Rückfrage.
- Dieses Repo ist öffentlich: keine Namen oder Inhalte privater Repos, keine internen Hosts, Projekt-IDs oder App-Pfade hineinschreiben, auch nicht in Commit-Nachrichten.

## Für dieses Repo

- Die täglichen Daten-Commits des Bots auf `main` sind gewollt. Sessions ändern `data/` nie von Hand.
- Das Format von `data/latest.json` ist eine Schnittstelle für v2: ändern nur zusammen mit der passenden Änderung in der App.
- CoinGecko-Schlüssel nur als Repo-Secret; der Analyst-Key aus dem Hackathon läuft am 31.12.2026 aus.

## Immer

- Ein Agent handelt nie: kein Swap, keine Order, keine Überweisung, keine Signatur mit echtem Geld.
- Schlüssel und `.env`-Werte nie ins Repo, in Logs oder in den Chat. Variablennamen lesen ist in Ordnung, Werte nicht.
- Ein Bericht über Code ist eine Beschreibung, keine Messung. Lieber ein Strich als eine Zahl ohne Quelle.
