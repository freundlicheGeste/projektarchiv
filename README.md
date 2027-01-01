# Das Archiv

Ein Archiv der eigenen Softwareprojekte – als fortlaufendes Buch. Jedes Projekt wird ein Kapitel: was es tut, wie es entstanden ist und was sich über die Versionen verändert hat.

**Live:** https://freundlichegeste.github.io/projektarchiv/

Keine Downloads, keine Werbung, keine Tracker.

## Aufbau

| Ordner | Inhalt |
|---|---|
| `work/web-arc/` | Generator, Theme und Inhalte der Website |
| `info/` | Beschreibung und Versionshistorie des Archivs |
| `docs/` | erzeugte Seite: Offline-Vorschau und GitHub-Pages-Auslieferung |
| `outputs/` | Build-Ausgabe, nicht im Repository |

Die Kapitel liegen bei den Projekten selbst: Jedes Projekt mit `info/Beschreibung.md` erscheint automatisch als Kapitel. Der Generator liest die Projektordner neben diesem Ordner und übernimmt `info/Beschreibung.md`, `info/Changelog.md` und `info/Versionshistorie.md`. Optional ergänzen `info/web/meta.json`, `info/web/kapitel.md` und `info/web/media/` ein Kapitel um Badges, Erzähltext und Medien.

## Bauen & Veröffentlichen

```bash
cd work/web-arc
./preview-web.sh
```

Voraussetzung ist Python 3. `preview-web.sh` baut die Seite nach `docs/` und öffnet sie im Standardbrowser; alternativ `./build-web.sh` ausführen. GitHub Pages liefert `docs/` aus dem Branch `main` aus. Veröffentlichen ohne Neubau: `work/web-arc/deploy-web.sh`. Mit Neubau, Commit und Push per Doppelklick: `Archiv aktualisieren.command` im Projektordner.

Statisches HTML, CSS und JavaScript ohne Framework und ohne externe Ressourcen. `docs/` und `outputs/website/` werden erzeugt und nicht von Hand bearbeitet.
