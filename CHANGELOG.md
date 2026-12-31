# Changelog

Alle nennenswerten Änderungen an diesem Projekt werden in dieser Datei
dokumentiert. Das Format orientiert sich an
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/); die Versionierung
folgt [Semantic Versioning](https://semver.org/lang/de/).

## [0.3.2] - 2026-12-31

### Geändert

- Angaben nach den Richtlinien des Home-Assistant-Marketplace: Kategorien,
  Verbindungsart, Verantwortliche, Dokumentations- und Fehlerlink des Forks
- Installationsanleitung für den Marketplace

## [0.3.1] - 2026-12-31

### Behoben

- Ein nicht lesbarer Monat verwirft nicht mehr alle älteren; er wird protokolliert

## [0.3.0] - 2026-12-31

### Geändert

- Bis zu zehn Jahre Historie abfragen statt nur 24 Monate
- Ältere Monate nur einmal je Start abrufen
- Ein nicht lesbarer alter Monat verhindert nicht mehr den Import der neueren

### Behoben

- Warnung beim Beenden: die HTTP-Sitzung wird gelöst statt geschlossen

## [0.2.0] - 2026-12-31

### Hinzugefügt

- Import aller verfügbaren Monate als Langzeitstatistiken

## [0.1.0] - 2026-09-02

### Hinzugefügt

- Einrichtung über die Home-Assistant-Oberfläche mit E-Mail-Adresse und Passwort
- Automatische Erkennung der zugeordneten Nutzeinheiten
- Sensoren für Warmwasserenergie, Warmwasservolumen und Heizenergie
- Optionaler Sensor für Heizkostenverteiler-Einheiten (HCU)
- Automatische Aktualisierung im Abstand von zwölf Stunden
- Erneute Authentifizierung nach ungültig gewordenen Zugangsdaten
- Deutsche und englische Übersetzungen
- Anonymisierte Diagnoseinformationen

[0.1.0]: https://github.com/matze19999/home-assistant-techem/releases/tag/v0.1.0
[0.3.2]: https://github.com/1sthandy/home-assistant-techem/releases/tag/0.3.2
