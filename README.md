# sweepcli

`sweepcli` is a command‑line assistant for defensive RF sweeping. It
orchestrates commodity software defined radios (SDRs) and common
system utilities to help operators perform repeatable, documented
inspections of rooms for unwanted radio frequency (RF) emitters.

The tool does **not** magically detect covert devices by itself –
expert interpretation and physical inspection are still required – but
it provides a structured workflow and evidence capture pipeline so
that sweeps are consistent and findings are tracked over time.

## Features

* Case management: group scans, notes and findings per room.
* Baseline sweeps: record the quiet RF environment for later comparison.
* Quick sweeps: capture the current spectrum and highlight anomalies.
* Targeted inspection: focus on suspicious frequencies with higher
  resolution.
* Wi‑Fi and Bluetooth inventory: list nearby devices using `nmcli`,
  `iwlist`, `hcitool` or `bluetoothctl` when available.
* Floorplan annotations: mark objects of interest and include them in
  reports.
* Report generation: produce HTML (and optionally PDF) reports with
  tables of scans, findings and notes.
* Extensible radio abstraction: support for RTL‑SDR, HackRF and
  bladeRF (simulation fallback when native tools are absent).

## Installation

Clone this repository and install the dependencies:

```bash
git clone <repository-url>
cd sweepcli
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Optionally install [WeasyPrint](https://weasyprint.org/) if you wish
to generate PDF reports:

```bash
pip install weasyprint
```

## Usage

The entry point is `sweep`:

```bash
python -m sweepcli --help
```

### Create a case

```bash
python -m sweepcli init new myoffice --room "Main Conference Room" --operator Alice --floorplan /path/to/floorplan.png
```

### List existing cases

```bash
python -m sweepcli init list
```

### Run a baseline sweep

```bash
python -m sweepcli baseline run myoffice --radio rtlsdr --start 88 --end 108 --duration 10
```

### Perform a quick sweep and compare to baseline

```bash
python -m sweepcli quick run myoffice --radio rtlsdr --start 88 --end 108 --duration 5 --compare
```

### Inspect a specific frequency

```bash
python -m sweepcli inspect run myoffice 433.92 --span 0.5 --radio hackrf --compare
```

### Scan Wi‑Fi and Bluetooth

```bash
python -m sweepcli wifi scan myoffice
python -m sweepcli bluetooth scan myoffice
```

### Mark objects on the floorplan

Coordinates are normalised (0–1) relative to the image width and height.

```bash
python -m sweepcli mark add myoffice "Desk Power Strip" 0.42 0.64 --note "Under desk power strip"
```

### Add a note

```bash
python -m sweepcli note add myoffice "Noticed intermittent burst near the wall clock."
```

### Compare existing scans to baseline

```bash
python -m sweepcli compare run myoffice --scan-id <scan-id>
```

### Generate a report

```bash
python -m sweepcli report generate myoffice --pdf
```

This will produce an HTML (and optionally PDF) report in the case
directory (`~/.sweepcli/myoffice`).

## Data storage

By default sweepcli stores all case data in `~/.sweepcli`. You can
override this by setting the environment variable `SWEEPCLI_HOME` to
another directory. Each case resides in its own subdirectory
containing `case.json`, captured scan CSV files and generated
reports.

## Limitations

* The tool cannot detect passive or powered‑off devices. Only
  transmitting devices can be detected.
* Anomalies are based on simple heuristics; false positives and
  negatives are possible. Operator judgement is required.
* Real scanning commands (`rtl_power`, `hackrf_sweep`, etc.) must be
  installed and available in `$PATH`. When absent, sweepcli falls
  back to simulated data for development purposes.
* Wi‑Fi and Bluetooth inventories depend on the presence of
  appropriate system utilities (`nmcli`, `iwlist`, `hcitool`,
  `bluetoothctl`) and the necessary permissions.

## Contributing

Feel free to fork this project and submit improvements. Pull
requests are welcome!