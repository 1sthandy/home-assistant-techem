<p align="center">
  <img src="assets/icon.svg" width="112" alt="Techem Integration">
</p>

<h1 align="center">Techem für Home Assistant</h1>

<p align="center">
  Monatliche Warmwasser- und Heizungsverbräuche aus dem deutschen
  Techem-Mieterportal in Home Assistant.
</p>

<p align="center">
  <a href="https://github.com/1sthandy/home-assistant-techem/releases"><img src="https://img.shields.io/github/v/release/1sthandy/home-assistant-techem?style=flat-square" alt="GitHub Release"></a>
  <a href="https://github.com/1sthandy/home-assistant-techem/actions/workflows/validate.yml"><img src="https://img.shields.io/github/actions/workflow/status/1sthandy/home-assistant-techem/validate.yml?branch=main&amp;style=flat-square&amp;label=Validierung" alt="Validierung"></a>
  <a href="https://github.com/1sthandy/home-assistant-techem/blob/main/LICENSE"><img src="https://img.shields.io/github/license/1sthandy/home-assistant-techem?style=flat-square" alt="MIT-Lizenz"></a>
  <img src="https://img.shields.io/badge/Marketplace-Custom-41BDF5?style=flat-square" alt="Marketplace Custom Repository">
</p>

> [!IMPORTANT]
> Dies ist eine inoffizielle Community-Integration. Sie steht in keiner
> Verbindung zu Techem und wird nicht von Techem unterstützt.

Dies ist ein Fork von [matze19999/home-assistant-techem](https://github.com/matze19999/home-assistant-techem) von matze19999.
Er ergänzt den Import der Verbrauchshistorie.

## Funktionen

- Einrichtung vollständig über die Home-Assistant-Oberfläche
- Anmeldung nur mit E-Mail-Adresse und Passwort des Techem-Mieterportals
- Automatische Erkennung aller dem Konto zugeordneten Nutzeinheiten
- Warmwasserverbrauch als Energie und Volumen
- Heizungsverbrauch als Energie und – sofern verfügbar – Heizkostenverteiler-Einheiten
- Automatische Aktualisierung und erneute Anmeldung bei abgelaufener Sitzung
- Deutsche und englische Übersetzungen
- Datenschutzfreundliche Diagnoseinformationen ohne E-Mail-Adresse, Passwort oder Nutzeinheiten-ID
- Keine zusätzlichen Python-Abhängigkeiten

## Voraussetzungen

- Home Assistant **2026.8.0** oder neuer
- Ein aktives Konto im [deutschen Techem-Mieterportal](https://mieter.techem.de/de)
- Mindestens eine dem Konto zugeordnete Nutzeinheit mit verfügbaren Verbrauchsdaten
- Internetzugriff von Home Assistant auf das Techem-Mieterportal und den zugehörigen Anmeldedienst

## Installation

### Marketplace (empfohlen)

[![Repository im Marketplace öffnen](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=1sthandy&repository=home-assistant-techem&category=integration)

Alternativ lässt sich das Repository von Hand hinzufügen:

1. **Einstellungen → Marketplace** öffnen.
2. **Über Link hinzufügen** wählen und `https://github.com/1sthandy/home-assistant-techem` eintragen.
3. Nach **Techem** suchen und die Integration herunterladen.
4. Home Assistant neu starten.

Ist das Original bereits installiert, müssen zuerst der Techem-Eintrag und das
Original entfernt werden, weil beide dieselbe Domain `techem` verwenden.

### Manuelle Installation

1. Die [aktuelle Version](https://github.com/1sthandy/home-assistant-techem/releases/latest) herunterladen.
2. Den Ordner `custom_components/techem` nach
   `<config>/custom_components/techem` kopieren.
3. Home Assistant neu starten.

Die fertige Struktur muss so aussehen:

```text
<config>/
└── custom_components/
    └── techem/
        ├── __init__.py
        ├── api.py
        ├── config_flow.py
        ├── manifest.json
        └── ...
```

## Einrichtung

1. In Home Assistant **Einstellungen → Geräte & Dienste** öffnen.
2. **Integration hinzufügen** wählen.
3. Nach **Techem** suchen.
4. E-Mail-Adresse und Passwort des Techem-Mieterportals eingeben.

Weitere Angaben wie Nutzeinheiten-IDs oder API-Schlüssel sind nicht nötig. Die
Integration liest die dem Konto zugeordneten Nutzeinheiten automatisch aus.
Für jede Nutzeinheit wird ein eigenes Gerät angelegt.

## Sensoren

| Sensor | Einheit | Standardmäßig aktiv | Beschreibung |
| --- | --- | :---: | --- |
| Warmwasser Energie | kWh | Ja | Energie für die Warmwasserbereitung |
| Warmwasser Volumen | m³ | Ja | Verbrauchtes Warmwasservolumen |
| Heizung Energie | kWh | Ja | Gemeldeter Heizenergieverbrauch |
| Heizung Einheiten | HCU | Nein | Einheiten des Heizkostenverteilers, sofern von Techem geliefert |

Der HCU-Sensor ist standardmäßig deaktiviert. Er kann auf der jeweiligen
Geräteseite unter **Entitäten** aktiviert werden.

Jeder Sensor enthält zusätzlich – soweit von Techem geliefert – folgende
Attribute:

| Attribut | Bedeutung |
| --- | --- |
| `period` | Abrechnungsmonat im Format `JJJJ-MM` |
| `status` | Status des Messwerts |
| `quality` | Qualitätsangabe des Messwerts |
| `created_at` | Zeitpunkt, zu dem der Wert bei Techem erstellt wurde |

## Aktualisierung der Daten

Die Integration prüft alle zwölf Stunden den neuesten verfügbaren
Abrechnungsmonat. Techem stellt im Mieterportal Monatswerte bereit; die
Sensoren sind daher keine Live-Zähler. Ein neuer Wert erscheint erst, nachdem
Techem den jeweiligen Monat veröffentlicht hat.

Die Energie- und Wassersensoren liefern Langzeitstatistiken und können in den
passenden Home-Assistant-Dashboards verwendet werden. Ein fehlender aktueller
Kalendermonat ist nicht automatisch ein Fehler – häufig liegt bei Techem noch
kein neuer Monatswert vor.

## Verbrauchshistorie

Alle Monate, die Techem liefert (höchstens 120), werden als externe
Langzeitstatistiken gespeichert. Jeder Wert steht am Ersten seines Monats.
Ältere, bereits gespeicherte Monate bleiben erhalten, auch wenn Techem sie
nicht mehr liefert.

| Statistik | Einheit |
| --- | --- |
| Techem Heizung Energie | kWh |
| Techem Heizung Einheiten | HCU |
| Techem Warmwasser Energie | kWh |
| Techem Warmwasser Volumen | m³ |

Die Statistiken lassen sich im Energie-Dashboard oder in einer
Statistik-Karte verwenden:

```yaml
type: statistics-graph
title: Heizung je Monat
chart_type: bar
period: month
days_to_show: 730
stat_types:
  - change
entities:
  - techem:<nutzeinheit>_heating_kwh
```

Die genaue ID steht unter **Entwicklerwerkzeuge → Statistiken**.

## Beispiel für ein Dashboard

Die tatsächlichen Entity-IDs können je nach Sprache und vorhandenen Geräten
abweichen und müssen gegebenenfalls angepasst werden.

```yaml
type: entities
title: Techem Verbrauch
entities:
  - entity: sensor.techem_verbrauch_warmwasser_energie
    name: Warmwasser – Energie
  - entity: sensor.techem_verbrauch_warmwasser_volumen
    name: Warmwasser – Volumen
  - entity: sensor.techem_verbrauch_heizung_energie
    name: Heizung
```

## Fehlerbehebung

### Techem erscheint nicht in der Integrationssuche

- Prüfen, ob der Ordner exakt `custom_components/techem` heißt.
- Prüfen, ob sich `manifest.json` direkt in diesem Ordner befindet.
- Home Assistant vollständig neu starten.
- Bei einer Installation über den Marketplace gegebenenfalls den Browser-Cache aktualisieren.

### Anmeldung fehlgeschlagen

- Die Anmeldung zuerst direkt im
  [Techem-Mieterportal](https://mieter.techem.de/de) testen.
- Auf zusätzliche Leerzeichen in der E-Mail-Adresse achten.
- Bei geändertem Passwort in Home Assistant die angebotene erneute Anmeldung
  durchführen.

### Keine Nutzeinheit gefunden

Die Integration kann nur Nutzeinheiten verwenden, die auch im Mieterportal
dem angemeldeten Konto zugeordnet sind. Sind dort keine Verbrauchsdaten
sichtbar, kann die Integration ebenfalls keine Sensoren anlegen.

### Sensoren sind nicht verfügbar oder werden nicht aktualisiert

- Erreichbarkeit des Mieterportals vom Home-Assistant-System prüfen.
- Unter **Einstellungen → System → Protokolle** nach `techem` suchen.
- Über **Einstellungen → Geräte & Dienste → Techem → Herunterladen der
  Diagnose** anonymisierte Diagnoseinformationen erzeugen.

Für eine ausführlichere Protokollierung kann vorübergehend Folgendes in die
`configuration.yaml` eingetragen werden:

```yaml
logger:
  logs:
    custom_components.techem: debug
```

Nach der Fehlersuche sollte die zusätzliche Protokollierung wieder entfernt
werden.

## Datenschutz und Sicherheit

- Die Zugangsdaten werden als Home-Assistant-Konfigurationseintrag auf dem
  eigenen Home-Assistant-System gespeichert.
- Die Kommunikation erfolgt direkt zwischen Home Assistant, dem
  Techem-Mieterportal und dem von Techem eingesetzten Azure-B2C-Anmeldedienst.
- Zugriffs- und Aktualisierungstoken werden nur im Arbeitsspeicher gehalten.
- Die Integration enthält weder Telemetrie noch einen eigenen Vermittlungsdienst.
- Diagnoseexporte entfernen E-Mail-Adresse, Passwort und Nutzeinheiten-IDs.

Wie bei jeder Custom Integration sollten Sicherungen des Home-Assistant-
Konfigurationsverzeichnisses geschützt aufbewahrt werden.

## Technische Hinweise und Einschränkungen

Die Anmeldung verwendet den OAuth2-/PKCE-Ablauf des Mieterportals. Die
Verbrauchsdaten werden anschließend direkt über dessen Schnittstelle
abgerufen. Da Techem keine stabile öffentliche API für diesen Anwendungsfall
dokumentiert, können Änderungen am Portal eine Anpassung der Integration
erforderlich machen.

Aktuelle Einschränkungen:

- Unterstützt wird das deutsche Techem-Mieterportal.
- Die Sensoren zeigen jeweils den neuesten verfügbaren Monatswert.
- Historische Monate werden nicht als separate Entitäten angelegt.
- Eine Mehrfaktor-Anmeldung oder zusätzliche interaktive Anmeldeschritte werden
  derzeit nicht unterstützt.

## Deinstallation

1. Unter **Einstellungen → Geräte & Dienste** den Techem-Eintrag entfernen.
2. Bei manueller Installation den Ordner `custom_components/techem` löschen.
3. Home Assistant neu starten.

## Entwicklung

Fehlerberichte und nachvollziehbare Verbesserungsvorschläge sind unter
[Issues](https://github.com/1sthandy/home-assistant-techem/issues) willkommen.
Bitte vor dem Erstellen eines Fehlerberichts prüfen, ob bereits ein passender
Eintrag existiert, und wenn möglich die anonymisierten Home-Assistant-
Diagnosedaten beifügen.

Änderungen werden automatisiert mit
[Hassfest](https://github.com/home-assistant/actions) und der
[Marketplace-Validierung](https://contributors.home-assistant.io/marketplace/reference/validation/) geprüft.

## Lizenz

Veröffentlicht unter der [MIT-Lizenz](LICENSE).

Techem sowie zugehörige Namen und Kennzeichen sind Eigentum ihrer jeweiligen
Rechteinhaber. Dieses Projekt ist nicht offiziell, nicht mit Techem verbunden
und wird ohne Gewährleistung bereitgestellt.
