# Infusion Pump Medication Record Cross-Validation System

This system performs bidirectional temporal alignment between actual infusion pump waveform data and HIS (Hospital Information System) medication records, detecting anomalies such as "pump has records but HIS has no billing," "HIS has billing but pump has no records," and "dosage/rate inconsistencies." It outputs department reconciliation ledgers and uses LLMs to generate draft explanatory notes for nurse managers and medical insurance offices to review (presented as neutral reference material, not accusatory narratives).

## Core Features

- **Bidirectional Temporal Alignment**: Matches infusion pump events with HIS records by patient ID, aligning medication times within a configurable time window (default tolerance: 15 minutes)
- **Four Types of Difference Detection**:
  - Type A: Pump has records but HIS has no billing
  - Type B: HIS has billing but pump has no records
  - Type C: Dosage inconsistency (exceeds threshold)
  - Type D: Time difference exceeds threshold
- **Difference Explanation Drafts**: Calls a local LLM (e.g., Ollama) to generate draft explanatory notes for manual review and modification
- **Visual Reports**: HTML reports, Gantt chart timelines, and CLI output

## Tech Stack

- **Python**: Core engine (data models, temporal alignment, difference detection, report generation)
- **TypeScript/Node.js**: CLI command-line tool
- **HTML/JS/CSS**: Visualization page

## Technical Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│              Infusion Pump Medication Record Cross-Validation System │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────────┐    ┌──────────────┐                              │
│  │  Pump JSON   │    │  HIS JSON    │                              │
│  │ (Pump Events)│    │(Medication Records)│                         │
│  └──────┬───────┘    └──────┬───────┘                              │
│         │                   │                                       │
│         ▼                   ▼                                       │
│  ┌─────────────────────────────────────┐                            │
│  │         Data Adapter Layer          │                            │
│  │  ┌─────────────┐ ┌─────────────┐   │                            │
│  │  │ PumpAdapter  │ │ HisAdapter   │   │                            │
│  │  │ (Pump Data)  │ │ (HIS Load)   │   │                            │
│  │  └─────────────┘ └─────────────┘   │                            │
│  └──────────────────┬──────────────────┘                            │
│                     │                                               │
│                     ▼                                               │
│  ┌─────────────────────────────────────┐                            │
│  │           Core Engine Layer         │                            │
│  │  ┌─────────────────┐ ┌────────────┐  │                            │
│  │  │ TimeAlignment   │ │ DiffDetection│ │                            │
│  │  │ Engine          │ │ Rules        │  │                            │
│  │  │ (Temporal Align)│ │ (Diff Detect)│  │                            │
│  │  └─────────────────┘ └────────────┘  │                            │
│  └──────────────────┬──────────────────┘                            │
│                     │                                               │
│                     ▼                                               │
│  ┌─────────────────────────────────────┐                            │
│  │           Output Layer              │                            │
│  │  ┌─────────────┐ ┌─────────────┐   │                            │
│  │  │HtmlReportGen │ │LLMPhrase    │   │                            │
│  │  │(HTML Report) │ │Generator    │   │                            │
│  │  └─────────────┘ └─────────────┘   │                            │
│  └──────────────────┬──────────────────┘                            │
│                     │                                               │
├─────────────────────┼───────────────────────────────────────────────┤
│                     ▼                                               │
│  ┌─────────────────────────────────────┐                            │
│  │         Interface Layer            │                            │
│  │  ┌─────────────┐ ┌─────────────┐   │                            │
│  │  │ Python CLI   │ │ TypeScript  │   │                            │
│  │  │ (src/cli.py) │ │ CLI (cli/) │   │                            │
│  │  └─────────────┘ └─────────────┘   │                            │
│  │  ┌─────────────┐ ┌─────────────┐   │                            │
│  │  │  HTML View   │ │  Gantt      │   │                            │
│  │  │ (web/)      │ │ Timeline    │   │                            │
│  │  └─────────────┘ └─────────────┘   │                            │
│  └─────────────────────────────────────┘                            │
└─────────────────────────────────────────────────────────────────────┘
```

## Core Modules

```
infusion-pump-verifier/
├── src/                          # Python Core Engine
│   ├── data_adapters/            # Data Adapter Layer
│   │   ├── pump_adapter.py       #   Infusion pump data loader
│   │   ├── pump_schema.py        #   Infusion pump data model
│   │   ├── his_adapter.py        #   HIS data loader
│   │   └── his_schema.py         #   HIS data model
│   ├── engines/                  # Core Engine Layer
│   │   ├── time_alignment_engine.py  # Temporal alignment
│   │   └── diff_detection_rules.py   # Difference detection rules
│   ├── output/                   # Output Layer
│   │   ├── report_generator.py   #   HTML report generation
│   │   └── llm_phrase_module.py  #   LLM phrasing generation
│   ├── cli.py                    # Python CLI entry point
│   └── utils/                    # Utility functions
├── cli/                          # TypeScript CLI
│   ├── src/
│   │   └── index.ts              #   TypeScript main program
│   ├── package.json
│   └── tsconfig.json
├── web/                          # HTML Visualization
│   ├── index.html                #   Main page
│   ├── styles.css                #   Styles
│   ├── app.js                    #   Interaction logic
│   └── timeline.js               #   Gantt chart timeline
├── data/samples/                 # Sample Data
│   ├── pump_events.json          #   Infusion pump event samples
│   └── his_records.json          #   HIS medication record samples
└── requirements.txt              # Python Dependencies
```

## Local Installation

### Python Environment

```bash
# After cloning the project, create a virtual environment
cd infusion-pump-verifier
python -m venv .venv

# Activate the virtual environment
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Node.js Environment (CLI Tool)

```bash
cd infusion-pump-verifier/cli
npm install
```

## Quick Start

### Method 1: Python CLI (Recommended)

```bash
# Enter project directory
cd infusion-pump-verifier

# Create virtual environment (if not already created)
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run reconciliation (text output)
python -m src.cli \
  --pump-data data/samples/pump_events.json \
  --his-data data/samples/his_records.json \
  --output-format text

# Run reconciliation (JSON output)
python -m src.cli \
  --pump-data data/samples/pump_events.json \
  --his-data data/samples/his_records.json \
  --output-format json

# Generate HTML report
python -m src.cli \
  --pump-data data/samples/pump_events.json \
  --his-data data/samples/his_records.json \
  --output-html output/report.html

# Customize time window tolerance (minutes)
python -m src.cli \
  --pump-data data/samples/pump_events.json \
  --his-data data/samples/his_records.json \
  --time-window 30 \
  --output-format text
```

### Method 2: TypeScript CLI

```bash
cd infusion-pump-verifier/cli
npm install
npx ts-node src/index.ts \
  --pump-data ../data/samples/pump_events.json \
  --his-data ../data/samples/his_records.json \
  --format text
```

### CLI Output Example

```
=== Infusion Pump Medication Record Cross-Validation Report ===
Reconciliation Time Window: 15 minutes
Total: 50 pump records, 50 HIS records

【Difference Summary】
Type  | Count
------|-----
A     |   5    (Pump has, HIS missing)
B     |   4    (HIS has, Pump missing)
C     |   3    (Dosage mismatch)
D     |   2    (Time difference too large)

【Severity Distribution】
critical | warning | info
---------|---------|------
    3    |    7    |   4

【Difference Details】
--------------------------------------------------
[CRITICAL] Type A - Pump has records but HIS has no billing
Patient: Zhang San | Bed: ICU-03 | Pump ID: PUMP-001
Drug: Dopamine Hydrochloride Injection | Dosage: 50mg
Pump Start Time: 2024-03-15 08:30:00 | End Time: 2024-03-15 14:30:00
Note: Infusion pump has complete injection records, but HIS system has no medication billing for the corresponding time period

[WARNING] Type B - HIS has billing but pump has no records
Patient: Li Si | Bed: ICU-07 | Order ID: ORD-20240315042
Drug: Salbutamol Sulfate Injection | Dosage: 5mg
HIS Billing Time: 2024-03-15 10:00:00
Note: HIS system has billing records, but infusion pump has no corresponding injection records

[INFO] Type C - Dosage inconsistency
Patient: Wang Wu | Bed: ICU-05 | Pump ID: PUMP-003
Pump recorded dosage: 100ml | HIS recorded dosage: 95ml | Difference: 5ml
Note: Actual infusion volume from pump and HIS billing amount show discrepancy

--------------------------------------------------
```

### HTML Visualization

1. Open `web/index.html` directly in a browser
2. Click the "Load Data" button
3. Select `data/samples/pump_events.json` and `data/samples/his_records.json`
4. View the difference ledger table (supports filtering by type, patient, bed number)
5. Switch to the "Gantt Chart" tab to view timeline visualization
6. Export filtered results in CSV/JSON format

**Gantt Chart Legend**:
- Blue bars: Infusion pump active records
- Orange bars: Infusion pump paused records
- Green bars: HIS active records
- Red vertical lines: Difference detection points
- Hover to show details, click to jump to corresponding record

### LLM Integration (Optional)

The LLM module generates draft explanatory notes for differences, serving as reference material for nurse managers and medical insurance office manual review.

**Configuration Steps**:

1. Install Ollama
   ```bash
   # macOS/Linux
   brew install ollama

   # Windows: Download from https://ollama.ai

   # Pull a lightweight model (recommended)
   ollama pull llama3.2
   # Or use a Chinese model
   ollama pull qwen2.5
   ```

2. Start Ollama service
   ```bash
   ollama serve
   ```

3. Run reconciliation with LLM explanations
   ```bash
   python -m src.cli \
     --pump-data data/samples/pump_events.json \
     --his-data data/samples/his_records.json \
     --include-llm-descriptions \
     --output-html output/report_with_llm.html
   ```

4. Check the "LLM Explanation Draft" section in the HTML report

**Notes**:
- When Ollama service is unavailable, the system automatically falls back to preset template phrasing
- LLM explanations are for reference only and require manual verification and modification; they are not used as final determination basis

## Difference Type Definitions

| Type | Description | Severity |
|------|-------------|----------|
| A | Pump has records but HIS has no billing | warning/critical |
| B | HIS has billing but pump has no records | warning/critical |
| C | Dosage inconsistency (exceeds threshold) | info/warning |
| D | Time difference exceeds threshold | info/warning |

## CLI Parameter Reference

| Parameter | Description | Default |
|-----------|-------------|---------|
| `--pump-data` | Infusion pump data file path (JSON) | Required |
| `--his-data` | HIS medication record file path (JSON) | Required |
| `--time-window` | Time window tolerance (minutes) | 15 |
| `--output-format` | Output format: `text`/`json` | text |
| `--output-html` | HTML report output path | - |
| `--include-llm-descriptions` | Generate LLM explanation drafts | false |
| `--verbose` | Show detailed logs | false |
| `--dose-threshold` | Dosage difference threshold (ml) | 10 |
| `--pump-id` | Only analyze specified pump ID | - |
| `--patient-id` | Only analyze specified patient ID | - |

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
