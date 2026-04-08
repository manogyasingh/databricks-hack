# Databricks Setup Guide for AI PDF Form Filler

This guide walks you through setting up the AI PDF Form Filler application on Databricks Free Edition.

## Prerequisites

- Databricks account (Free Edition works)
- Access to Unity Catalog
- SQL Warehouse (Serverless or Classic)
- API keys for:
  - **OpenRouter** (for Vision LLM) - https://openrouter.ai/
  - **Sarvam AI** (for Indian language TTS/STT) - https://dashboard.sarvam.ai/

---

## Quick Start

1. Create Unity Catalog resources (schema, volumes, tables)
2. Configure Databricks Secrets
3. Deploy the Databricks App
4. Test the application

---

## Step 1: Create Unity Catalog Resources

### Option A: Run Setup SQL in SQL Editor

1. Go to **SQL Editor** in your Databricks workspace
2. Connect to your SQL Warehouse
3. Copy and run the contents of `setup/create_tables.sql`

### Option B: Run in Notebook

1. Create a new notebook
2. Attach to a cluster with Unity Catalog access
3. Run:

```sql
%sql
-- Create schema
CREATE SCHEMA IF NOT EXISTS workspace.pdf_forms;

-- Create volumes
CREATE VOLUME IF NOT EXISTS workspace.pdf_forms.uploads;
CREATE VOLUME IF NOT EXISTS workspace.pdf_forms.filled;

-- Create tables
CREATE TABLE IF NOT EXISTS workspace.pdf_forms.form_submissions (
    submission_id STRING,
    user_id STRING,
    original_pdf_path STRING,
    filled_pdf_path STRING,
    num_pages INT,
    num_fields INT,
    voice_mode_used BOOLEAN,
    language_used STRING,
    created_at TIMESTAMP,
    processing_time_seconds FLOAT
) USING DELTA;

CREATE TABLE IF NOT EXISTS workspace.pdf_forms.form_fields (
    field_id STRING,
    submission_id STRING,
    page_number INT,
    field_label STRING,
    field_type STRING,
    field_value STRING,
    bbox_coordinates STRING,
    input_method STRING,
    raw_transcription STRING,
    cleaned_value STRING
) USING DELTA;

CREATE TABLE IF NOT EXISTS workspace.pdf_forms.audit_log (
    log_id STRING,
    submission_id STRING,
    action STRING,
    details STRING,
    timestamp TIMESTAMP
) USING DELTA;
```

---

## Step 2: Configure Databricks Secrets

### Create a Secret Scope

```bash
# Using Databricks CLI
databricks secrets create-scope pdf-form-filler
```

Or via the Secrets UI at `https://<workspace-url>#secrets/createScope`

### Add Required Secrets

```bash
# OpenRouter API Key (for Vision LLM)
databricks secrets put-secret pdf-form-filler openrouter-api-key

# Sarvam AI API Key (for Indian language voice)
databricks secrets put-secret pdf-form-filler sarvam-api-key

# SQL Warehouse HTTP Path
databricks secrets put-secret pdf-form-filler sql-warehouse-http-path
```

### Find Your SQL Warehouse HTTP Path

1. Go to **SQL Warehouses** in your workspace
2. Click on your warehouse
3. Go to **Connection details** tab
4. Copy the **HTTP path** (looks like `/sql/1.0/warehouses/xxxxx`)

---

## Step 3: Grant Permissions

The app runs as a service principal. Grant it access to your resources:

```sql
-- Replace <app-service-principal> with your app's service principal name
-- You can find this after deploying the app in the app settings

-- Catalog access
GRANT USE CATALOG ON CATALOG workspace TO `<app-service-principal>`;

-- Schema access
GRANT USE SCHEMA ON SCHEMA workspace.pdf_forms TO `<app-service-principal>`;

-- Table access
GRANT SELECT, MODIFY ON TABLE workspace.pdf_forms.form_submissions TO `<app-service-principal>`;
GRANT SELECT, MODIFY ON TABLE workspace.pdf_forms.form_fields TO `<app-service-principal>`;
GRANT SELECT, MODIFY ON TABLE workspace.pdf_forms.audit_log TO `<app-service-principal>`;

-- Volume access
GRANT READ VOLUME, WRITE VOLUME ON VOLUME workspace.pdf_forms.uploads TO `<app-service-principal>`;
GRANT READ VOLUME, WRITE VOLUME ON VOLUME workspace.pdf_forms.filled TO `<app-service-principal>`;

-- SQL Warehouse access (do this in workspace settings)
-- Settings > Compute > SQL Warehouses > [Your Warehouse] > Permissions > Add <app-service-principal> with CAN USE
```

---

## Step 4: Deploy the App

### Option A: Databricks CLI (Recommended)

```bash
# Install/update Databricks CLI
pip install databricks-cli --upgrade

# Configure authentication
databricks configure

# Deploy the app
cd databricks_app
databricks apps deploy ai-pdf-form-filler --source-code-path .
```

### Option B: Via Workspace UI

1. Go to **Compute** > **Apps**
2. Click **Create App**
3. Name: `ai-pdf-form-filler`
4. Upload the `databricks_app` folder contents
5. The app will detect `app.yaml` and configure automatically

---

## Step 5: Verify Deployment

1. Go to **Compute** > **Apps** > `ai-pdf-form-filler`
2. Wait for status to show **Running**
3. Click **Open App** to access the Streamlit UI
4. Check the sidebar - API keys should show as "configured"

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    Databricks App (Streamlit)                    │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │  PDF Upload │  │ Voice Input │  │   Analytics Dashboard   │  │
│  └──────┬──────┘  └──────┬──────┘  └───────────┬─────────────┘  │
│         │                │                     │                 │
│         ▼                ▼                     │                 │
│  ┌─────────────────────────────────┐          │                 │
│  │      OpenRouter (Vision LLM)    │          │                 │
│  │      Qwen 2.5 VL 72B Instruct   │          │                 │
│  └─────────────────────────────────┘          │                 │
│         │                │                     │                 │
│         │                ▼                     │                 │
│         │  ┌─────────────────────────────┐    │                 │
│         │  │    Sarvam AI (Indian TTS/STT)│    │                 │
│         │  │    10+ Indian Languages      │    │                 │
│         │  └─────────────────────────────┘    │                 │
└─────────┼────────────────┼────────────────────┼─────────────────┘
          │                │                     │
          ▼                ▼                     ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Unity Catalog                                │
│  ┌────────────────────────────┐  ┌────────────────────────────┐ │
│  │   Volumes (PDF Storage)    │  │    Delta Lake Tables        │ │
│  │  • uploads/                │  │  • form_submissions         │ │
│  │  • filled/                 │  │  • form_fields              │ │
│  │                            │  │  • audit_log                │ │
│  └────────────────────────────┘  └────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

---

## Indian AI Models Used

### Sarvam AI
- **Company**: Sarvam AI (Bengaluru, India)
- **Models**: 
  - Saarika v2.5 (Speech-to-Text)
  - Bulbul (Text-to-Speech)
- **Languages Supported**: Hindi, Tamil, Telugu, Kannada, Malayalam, Marathi, Bengali, Gujarati, Punjabi, English (India)
- **Why**: Indian-made AI for Indian languages, supports hackathon criteria

---

## Delta Lake Value

The app uses Delta Lake for:

1. **Form Submissions Table**: Tracks all form submissions with metadata
2. **Form Fields Table**: Stores individual field data for analysis
3. **Audit Log**: Complete audit trail of user actions
4. **Analytics Views**: Pre-built views for dashboard

### Sample Analytics Queries

```sql
-- Submission statistics
SELECT * FROM workspace.pdf_forms.submission_stats;

-- Language breakdown
SELECT * FROM workspace.pdf_forms.language_breakdown;

-- Daily trends
SELECT * FROM workspace.pdf_forms.daily_submissions;

-- Voice vs Text usage
SELECT 
    DATE(created_at) as date,
    SUM(CASE WHEN voice_mode_used THEN 1 ELSE 0 END) as voice_count,
    SUM(CASE WHEN NOT voice_mode_used THEN 1 ELSE 0 END) as text_count
FROM workspace.pdf_forms.form_submissions
GROUP BY DATE(created_at)
ORDER BY date DESC;
```

---

## Troubleshooting

### "OpenRouter API key not found"
- Verify secret exists: `databricks secrets list-secrets pdf-form-filler`
- Check app.yaml has correct secretKeyRef

### "Could not upload to Volume"
- Check Volume permissions for app service principal
- Verify volumes exist: `SHOW VOLUMES IN workspace.pdf_forms`

### "No analytics data"
- Ensure SQL Warehouse is running
- Check `sql-warehouse-http-path` secret is set correctly
- Verify table permissions

### App won't start
- Check logs: **Apps** > Your App > **Logs**
- Verify requirements.txt has all dependencies
- Check app.yaml syntax

### Voice input not working
- Ensure Sarvam API key is configured
- Check browser allows microphone access
- Try a different browser (Chrome recommended)

---

## Local Development

To run locally for testing:

```bash
cd databricks_app

# Set environment variables
export OPENROUTER_API_KEY="your-key"
export SARVAM_API_KEY="your-key"
export DATABRICKS_HOST="https://your-workspace.cloud.databricks.com"
export DATABRICKS_TOKEN="your-token"
export SQL_WAREHOUSE_HTTP_PATH="/sql/1.0/warehouses/xxxxx"

# Install dependencies
pip install -r requirements.txt

# Run the app
streamlit run app.py
```

Note: Volume and Delta operations require valid Databricks credentials.

---

## File Structure

```
databricks_app/
├── app.yaml                    # Databricks App configuration
├── app.py                      # Main Streamlit application
├── requirements.txt            # Python dependencies
├── setup/
│   └── create_tables.sql       # Delta Lake setup SQL
└── utils/
    ├── __init__.py
    ├── databricks_storage.py   # Volume & Delta operations
    ├── llm_helper.py           # Vision LLM integration
    ├── pdf_processor.py        # PDF manipulation
    └── sarvam_helper.py        # Indian language TTS/STT
```

---

## Support

For issues:
1. Check the **Help** tab in the app
2. Review Databricks App logs
3. Verify all permissions are granted
4. Ensure API keys are valid and have credits
