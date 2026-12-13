# Projektarchiv (arc)

Das Projektarchiv ist eine statische Website, die alle Projekte aus dem CodeLab-Ordner als fortlaufendes Buch darstellt. Jedes Projekt wird ein Kapitel mit Erzähltext, Funktionen, Screenshots, Handbuch und einer Versionshistorie aus Changelog und Versionshistorie. Die Kapitel stehen in alphabetischer Reihenfolge und tragen die Nummer ihres Entstehens; jede Zeile im Inhaltsverzeichnis nennt Kapitelnummer, Version und Plattformen, die Chronik ordnet nach dem Datum und zeigt die Codebasis. Ein Umschalter sortiert das Verzeichnis alphabetisch oder chronologisch. Ein Generator liest die vorhandenen Projektordner, erzeugt alle Seiten und schreibt sie nach `outputs/website/`; veröffentlicht wird derselbe Stand über GitHub Pages. Es gibt keine Downloads, keine Analysedienste und keine externen Ressourcen.

## Funktionen

- **Kapitel aus Projektordnern** – jedes Projekt mit `info/Beschreibung.md` wird automatisch ein Kapitel; eine zentrale Liste muss nicht gepflegt werden.
- **Inhaltsverzeichnis** – ein einziges Verzeichnis ohne Teile, alphabetisch nach dem Anzeigenamen; ein Umschalter sortiert chronologisch, die Wahl bleibt im Browser gespeichert.
- **Plattform-Badges im Inhalt** – jede Zeile nennt Kapitelnummer und Version über den Plattform-Badges, auf denen das Projekt läuft (macOS, Windows, Android, Web); die Werte folgen den Codeordnern, `meta.json` kann sie übersteuern.
- **Kapitelkopf** – über jedem Kapitel steht die chronologische Nummer als „Kapitel 01“ (ältestes Projekt zuerst) mit Plattform- und Sprach-Badges; darunter folgen Version und Entstehungsmonat.
- **Sprach-Badges in der Chronik** – der Anhang nennt je Projekt die Codebasis (Swift, Kotlin, C#, Rust, TypeScript, HTML/CSS/JS).
- **Erzähltext je Kapitel** – optionaler Text aus `info/web/kapitel.md`; fehlt er, tritt die Einleitung der Beschreibung an seine Stelle.
- **Handbuch** – eine Seite je Projekt mit Bedienung, Einstellungen, Voraussetzungen, Berechtigungen, Technik und Tastenbelegung; die Funktionen stehen bereits im Kapitel.
- **Versionshistorie** – Changelog und Versionshistorie als Zeitleiste mit Version, Datum und Änderung.
- **Screenshots** – je Kapitel eine Galerie aus `info/web/media/screenshots/`: alle Bilder in gleicher Höhe (bis 400 px), die Breite folgt dem Seitenverhältnis; ein Klick öffnet die Vollansicht mit Bildunterschrift.
- **Medien-Schalter** – `media` in `work/web-arc/config.json` schaltet Aufmacher, Screenshots und Clips für alle Kapitel ein oder aus; die App-Icons bleiben davon unberührt. Bei `false` erscheinen die Kapitel nur mit Text.
- **Chronik** – Anhang mit allen Projekten nach dem Datum ihres ersten Eintrags, absteigend sortiert, mit Sprach-Badges.
- **RSS-Feed** – `feed.xml` führt die neuesten Versionsnotizen aller Projekte, jede Notiz verlinkt direkt auf ihre Version; die neueste Notiz trägt die Uhrzeit, zu der ihre Versionshistorie geschrieben wurde, sodass Reader sie zeitlich richtig einordnen und neue Einträge oben erscheinen. Der Feed ist im Seitenkopf verlinkt und in der Fußzeile erreichbar. Ohne neue Notiz bleibt die Datei unverändert, sodass ein Lauf ohne Änderung keinen Commit erzeugt.
- **Auffindbarkeit** – `sitemap.xml` und `robots.txt` listen alle Seiten; fehlende Adressen beantwortet eine eigene 404-Seite im Seitendesign.
- **Kacheln und Icons** – vorhandene App-Icons werden übernommen; Mods und Projekte ohne Icon erhalten eine Farbkachel mit ihrem Kürzel, deren Farbton fest aus dem Kürzel abgeleitet wird.
- **Suche im Inhaltsverzeichnis** – die Liste lässt sich nach Name, Kürzel, Kapitelnummer, Plattform oder Codebasis filtern, ohne Treffer erscheint ein Hinweis.
- **Darstellung** – der Kopf bietet einen Umschalter für Automatisch, Hell und Dunkel; die Wahl wird im Browser gespeichert, ohne Wahl folgt die Seite der Systemeinstellung.
- **Offline-Vorschau** – `build-web.sh` erzeugt `outputs/website/` und legt denselben Stand in `docs/` ab; `preview-web.sh` öffnet `docs/index.html` im Standardbrowser. `deploy-web.sh` veröffentlicht ausschließlich den bereits vorhandenen Stand.
- **Veröffentlichung mit einem Klick** – das doppelklickbare Script `Archiv aktualisieren.command` baut die Seite, legt sie in `docs/` ab, committet, pusht zu GitHub und meldet das Ergebnis als Mitteilung.

## Aufbau

```
info/web/
├── meta.json      Kapitelangaben (Kürzel, Kurzzeile, Badges, auszublendende Abschnitte)
├── kapitel.md     Erzähltext des Kapitels
└── media/
    ├── hero.mp4   Aufmachervideo (optional)
    ├── hero.jpg   Standbild dazu (optional)
    ├── screenshots/
    └── clips/
```

Fehlt `info/web/`, erscheint das Kapitel trotzdem mit Einleitung, Funktionen und Chronik.

## Technik

Reines HTML, CSS und JavaScript ohne Framework und ohne externe Abhängigkeiten. Der Generator `work/web-arc/tools/build.py` nutzt ausschließlich die Python-Standardbibliothek; Bilder werden mit `sips`, Videos mit `ffmpeg` aufbereitet, sofern vorhanden. Die Seiten verwenden relative Pfade und laufen deshalb auch unter einem Unterpfad wie `freundlichegeste.github.io/projektarchiv/`. Adressen von Icons, Favicon und Medienbildern tragen einen kurzen Inhalts-Hash; ein geändertes Bild erhält damit eine neue Adresse und erscheint sofort statt aus dem Browser-Cache.

## Start & Bau

```bash
cd work/web-arc
./preview-web.sh
```

`preview-web.sh` baut die Seite, legt sie in `docs/` ab und öffnet
`docs/index.html` im Standardbrowser. Veröffentlicht wird mit einem Doppelklick auf
`Archiv aktualisieren.command` im Projektordner; `deploy-web.sh` committet und
pusht den vorhandenen `docs/`-Stand, ohne ihn neu zu bauen.

## Berechtigungen

Keine besonderen Berechtigungen nötig. Der Build liest die Projektordner und schreibt ausschließlich nach `outputs/website/` und `docs/`.
