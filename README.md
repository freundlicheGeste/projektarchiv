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

Die Kapitel liegen bei den Projekten selbst: Der Generator liest die Projektordner neben diesem Ordner und übernimmt `info/Beschreibung.md`, `info/Changelog.md` und `info/Versionshistorie.md`. Daraus entstehen Inhaltsverzeichnis, Kapitelseiten, Handbuch, Versionshistorien und die Chronik.

## Bauen

```bash
cd work/web-arc
./preview-web.sh
```

`preview-web.sh` baut die Seite, legt sie in `docs/` ab und öffnet `docs/index.html` im Standardbrowser. Alternativ `./build-web.sh` ausführen und die Datei selbst öffnen; ein HTTP-Server ist nicht nötig. Voraussetzung ist Python 3; für die Medienaufbereitung werden optional `sips` und `ffmpeg` genutzt. Der Build erwartet die übrigen Projektordner neben diesem Ordner. Ob Aufmacher, Screenshots und Clips eingebunden werden, steuert `"media"` in `work/web-arc/config.json`; `false` baut die Seite ohne App-Bilder.

## Veröffentlichen

Mit einem Klick: im Finder `Archiv aktualisieren.command` doppelklicken. Das Script
baut die Seite, legt sie in `docs/` ab, committet, pusht und meldet das Ergebnis als
Mitteilung des Systems.

Ist der Stand bereits gebaut und geprüft, veröffentlicht ihn ohne Neubau:

```bash
work/web-arc/deploy-web.sh
```

GitHub Pages liefert `docs/` aus dem Branch `main` aus.

## Ein Projekt aufnehmen

Jedes Projekt mit `info/Beschreibung.md` erscheint automatisch als Kapitel. Für ein ausgebautes Kapitel kommen im jeweiligen Projekt dazu:

- `info/web/meta.json` – Plattform- oder Sprach-Badges, Status, Kurzzeile, auszublendende Abschnitte
- `info/web/kapitel.md` – Erzähltext des Kapitels
- `info/web/media/` – Aufmachervideo, Standbild, Screenshots

## Technik

Statisches HTML, CSS und JavaScript ohne Framework und ohne externe Ressourcen. Alle Pfade sind relativ, damit die Seite auch unter einem Unterpfad läuft. `docs/` und `outputs/website/` werden erzeugt und nicht von Hand bearbeitet.
