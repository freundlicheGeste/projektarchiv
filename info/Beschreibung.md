# Projektarchiv (arc)

Das Projektarchiv ist eine statische Website, die die vorhandenen Projekte als fortlaufendes Buch darstellt. Jedes Projekt wird ein Kapitel mit Erzähltext, Funktionen, Screenshots, Handbuch und Versionshistorie. Die Kapitel stehen in alphabetischer Reihenfolge und tragen die Nummer ihres Entstehens. Die Chronik ordnet die Projekte nach dem Datum ihres ersten Eintrags und zeigt die Codebasis. Ein Generator liest die Projektordner und erzeugt alle Seiten für die Veröffentlichung.

## Funktionen

- **Kapitel aus Projektordnern** – jedes Projekt mit einer Beschreibung wird automatisch ein Kapitel. Eine zentrale Liste muss nicht gepflegt werden.
- **Inhaltsverzeichnis** – ein einziges Verzeichnis ohne Teile, alphabetisch nach dem Anzeigenamen. Ein Umschalter sortiert chronologisch, die Wahl bleibt im Browser gespeichert.
- **Plattform-Badges im Inhalt** – jede Zeile nennt Kapitelnummer, Version und die Plattform-Badges, auf denen das Projekt läuft (macOS, Windows, Android, Web). Die Werte folgen den Projektordnern und lassen sich je Projekt übersteuern.
- **Kapitelkopf** – über jedem Kapitel steht die chronologische Nummer als „Kapitel 01“ (ältestes Projekt zuerst) mit Plattform- und Sprach-Badges. Darunter folgen Version und Entstehungsmonat.
- **Sprach-Badges in der Chronik** – der Anhang nennt je Projekt die Codebasis (Swift, Kotlin, C#, Rust, TypeScript, HTML/CSS/JS).
- **Erzähltext je Kapitel** – optionaler Text aus einer Kapiteldatei. Fehlt er, tritt die Einleitung der Beschreibung an seine Stelle.
- **Handbuch** – eine Seite je Projekt mit den Abschnitten aus der Beschreibung, etwa Bedienung, Einstellungen, Voraussetzungen, Berechtigungen und Technik. Eine Tastenbelegung kommt hinzu, sofern vorhanden. Die Funktionen stehen bereits im Kapitel.
- **Versionshistorie** – die Zeitleiste mit Version, Datum und Änderung. Ein ausführlicher Bericht wird ergänzt, sofern vorhanden.
- **Screenshots** – je Kapitel eine Galerie aus den hinterlegten Bildern. Alle Bilder haben dieselbe Höhe (bis 400 px), die Breite folgt dem Seitenverhältnis. Ein Klick öffnet die Vollansicht mit Bildunterschrift.
- **Medien-Schalter** – Aufmacher, Screenshots und Clips lassen sich für alle Kapitel gemeinsam ein- oder ausschalten. Die App-Icons bleiben davon unberührt.
- **Chronik** – Anhang mit allen Projekten nach dem Datum ihres ersten Eintrags, absteigend sortiert, mit Sprach-Badges.
- **RSS-Feed** – `feed.xml` führt die neuesten Versionsnotizen aller Projekte und verlinkt jede Notiz direkt auf ihre Version. Der Feed ist im Seitenkopf verlinkt und in der Fußzeile erreichbar.
- **Auffindbarkeit** – `sitemap.xml` und `robots.txt` listen alle Seiten. Fehlende Adressen beantwortet eine eigene 404-Seite im Seitendesign.
- **Kacheln und Icons** – vorhandene App-Icons werden übernommen. Projekte ohne Icon erhalten eine Farbkachel mit ihrem Kürzel, deren Farbton fest aus dem Kürzel abgeleitet wird.
- **Suche im Inhaltsverzeichnis** – die Liste lässt sich nach Name, Kürzel, Kapitelnummer, Plattform oder Codebasis filtern. Ohne Treffer erscheint ein Hinweis.
- **Darstellung** – der Kopf bietet einen Umschalter für Automatisch, Hell und Dunkel. Die Wahl wird im Browser gespeichert, ohne Wahl folgt die Seite der Systemeinstellung.

## Voraussetzungen

- Zum Bauen: Python 3. Optional werden `sips` für Bilder und `ffmpeg` für Videos genutzt, sofern vorhanden.
- Für Vorschau und Nutzung: aktueller Browser.
- Der Generator erwartet die Projektordner im übergeordneten Ordner.

## Berechtigungen

Keine besonderen Berechtigungen nötig.

## Technik

Reines HTML, CSS und JavaScript ohne Framework und ohne externe Abhängigkeiten. Der Generator nutzt ausschließlich die Python-Standardbibliothek. Bilder werden mit `sips`, Videos mit `ffmpeg` aufbereitet, sofern vorhanden. Die Seiten verwenden relative Pfade und laufen deshalb auch unter einem Unterpfad. Adressen von Icons, Favicon und Medienbildern tragen einen kurzen Inhalts-Hash. Ein geändertes Bild erhält damit eine neue Adresse und erscheint sofort statt aus dem Browser-Cache. Der Generator warnt beim Build bei fehlenden Plattform- oder Sprach-Badges und bei unbekannten Projektarten. Danach prüft er alle internen Links, Medienpfade und Anker und bricht bei toten Verweisen ab.

## Hinweise

- Fehlen eigene Kapitelangaben, erscheint das Kapitel trotzdem mit Einleitung und Funktionen.

## Start & Bau

- Bauen: `work/web-arc/build-web.sh`
- Ergebnis: `outputs/website/` (gespiegelt in `docs/`)

Für die Vorschau baut `preview-web.sh` die Seite und öffnet `docs/index.html` im Standardbrowser. `deploy-web.sh` veröffentlicht den vorhandenen `docs/`-Stand. Alternativ baut `Archiv aktualisieren.command` im Projektordner die Seite und veröffentlicht sie in einem Schritt.
