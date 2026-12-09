# Versionshistorie – Projektarchiv (arc)

| Version | Datum | Änderung |
|---------|-------|----------|
| 0.0.8 | 09.12.2026 | Icons, Favicon und Medienbilder tragen einen Inhalts-Hash in der Adresse, damit ein geändertes Bild sofort erscheint statt im Browser-Cache zu hängen; Feed-Einträge verlinken direkt auf ihre Version, `lastBuildDate` bleibt ohne neue Notiz stabil; dazu eine eigene 404-Seite, Sitemap, robots.txt und Vorschau-Metadaten für geteilte Links. |
| 0.0.7 | 09.12.2026 | Schalter `media` in config.json: bei false erscheinen Kapitel ohne Hero, Screenshots und Clips, Icons bleiben; erste Veröffentlichung ohne App-Bilder. |
| 0.0.6 | 09.12.2026 | build-web.sh legt die fertige Seite direkt in docs/ ab; preview-web.sh öffnet diesen Stand offline im Standardbrowser; deploy-web.sh veröffentlicht nur noch den vorhandenen docs-Stand. |
| 0.0.5 | 09.12.2026 | Chronik absteigend nach Ersteintrag sortiert; RSS-Feed mit den neuesten Versionsnotizen aller Projekte, im Seitenkopf eingebunden und in der Fußzeile verlinkt. |
| 0.0.4 | 08.12.2026 | Screenshot-Galerie auf einheitliche Höhe umgestellt: Bilder bis 400 px hoch, Breite nach Seitenverhältnis, Captions bündig, Einzelbild zentriert, Lightbox mit Bildunterschrift, Bilder auf 1600 px begrenzt. |
| 0.0.3 | 08.12.2026 | Projektnamen erscheinen auf der Webseite mit Leerzeichen: zusammengeschriebene Namen werden in Wörter getrennt (ADBDevices wird zu ADB Devices), Akronyme bleiben zusammen. |
| 0.0.2 | 08.12.2026 | Veröffentlichung mit einem Klick: doppelklickbares Script „Archiv aktualisieren.command“ baut, spiegelt, committet und pusht das Archiv und meldet das Ergebnis als Mitteilung. Generator bei Multi-Plattformen entschärft. Erkennt neueste Projektversion jetzt unabhängig. |
| 0.0.1 | 07.12.2026 | Erste Version: Buch-Layout mit Titelblatt, Vorwort, Teilen nach Plattform, Kapitelseiten, Dokumentationsseite, Werkstattbericht und Chronik; Generator liest alle Projektordner. |
