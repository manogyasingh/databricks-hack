-- ============================================================
-- Delta Lake Table Setup for AI PDF Form Filler
-- Run this in a Databricks notebook or SQL Editor
-- ============================================================

-- Use existing workspace catalog (default on Databricks Free Edition)
-- If you have a different catalog, replace 'workspace' with your catalog name

-- Create schema for PDF forms application
CREATE SCHEMA IF NOT EXISTS workspace.pdf_forms
COMMENT 'Schema for AI PDF Form Filler application data';

-- Use the schema
USE CATALOG workspace;
USE SCHEMA pdf_forms;

-- ============================================================
-- Create Unity Catalog Volumes for PDF storage
-- ============================================================

-- Volume for uploaded PDFs
CREATE VOLUME IF NOT EXISTS uploads
COMMENT 'Storage for uploaded PDF forms';

-- Volume for filled/processed PDFs
CREATE VOLUME IF NOT EXISTS filled
COMMENT 'Storage for filled/completed PDF forms';

-- ============================================================
-- Table 1: Form Submissions
-- Tracks each form submission with metadata
-- ============================================================

CREATE TABLE IF NOT EXISTS form_submissions (
    submission_id STRING NOT NULL COMMENT 'Unique identifier for submission',
    user_id STRING COMMENT 'User who submitted the form',
    original_pdf_path STRING COMMENT 'Volume path to original PDF',
    filled_pdf_path STRING COMMENT 'Volume path to filled PDF',
    num_pages INT COMMENT 'Number of pages in the PDF',
    num_fields INT COMMENT 'Number of form fields detected',
    voice_mode_used BOOLEAN COMMENT 'Whether voice input was used',
    language_used STRING COMMENT 'Language code used for voice (e.g., hi-IN)',
    created_at TIMESTAMP COMMENT 'When the submission was created',
    processing_time_seconds FLOAT COMMENT 'Total processing time in seconds'
)
USING DELTA
COMMENT 'Stores metadata for each form submission'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true'
);

-- ============================================================
-- Table 2: Form Fields
-- Stores individual field data for each submission
-- ============================================================

CREATE TABLE IF NOT EXISTS form_fields (
    field_id STRING NOT NULL COMMENT 'Unique identifier for field',
    submission_id STRING NOT NULL COMMENT 'Reference to form_submissions',
    page_number INT COMMENT 'Page number (0-indexed)',
    field_label STRING COMMENT 'Label/name of the field',
    field_type STRING COMMENT 'Type: text_box, text_line, checkbox',
    field_value STRING COMMENT 'Value entered by user',
    bbox_coordinates STRING COMMENT 'Bounding box as JSON array [x1,y1,x2,y2]',
    input_method STRING COMMENT 'How input was provided: voice, text',
    raw_transcription STRING COMMENT 'Raw voice transcription (if voice)',
    cleaned_value STRING COMMENT 'Cleaned/formatted value'
)
USING DELTA
COMMENT 'Stores individual form field data'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true'
);

-- ============================================================
-- Table 3: Audit Log
-- Tracks all user actions for auditing
-- ============================================================

CREATE TABLE IF NOT EXISTS audit_log (
    log_id STRING NOT NULL COMMENT 'Unique log entry ID',
    submission_id STRING COMMENT 'Related submission ID (if applicable)',
    action STRING NOT NULL COMMENT 'Action type: upload, analyze, fill_field, generate',
    details STRING COMMENT 'JSON with additional context',
    timestamp TIMESTAMP NOT NULL COMMENT 'When the action occurred'
)
USING DELTA
COMMENT 'Audit trail for all application actions'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true'
);

-- ============================================================
-- Useful Analytics Views
-- ============================================================

-- View: Submission Statistics
CREATE OR REPLACE VIEW submission_stats AS
SELECT 
    COUNT(*) as total_submissions,
    SUM(CASE WHEN voice_mode_used THEN 1 ELSE 0 END) as voice_submissions,
    SUM(CASE WHEN NOT voice_mode_used THEN 1 ELSE 0 END) as text_submissions,
    AVG(processing_time_seconds) as avg_processing_time,
    SUM(num_fields) as total_fields_filled,
    COUNT(DISTINCT language_used) as languages_used
FROM form_submissions;

-- View: Language Breakdown
CREATE OR REPLACE VIEW language_breakdown AS
SELECT 
    language_used,
    COUNT(*) as submission_count,
    AVG(processing_time_seconds) as avg_processing_time,
    SUM(num_fields) as total_fields
FROM form_submissions
GROUP BY language_used
ORDER BY submission_count DESC;

-- View: Daily Submissions
CREATE OR REPLACE VIEW daily_submissions AS
SELECT 
    DATE(created_at) as date,
    COUNT(*) as submissions,
    SUM(num_fields) as fields_filled,
    AVG(processing_time_seconds) as avg_time
FROM form_submissions
GROUP BY DATE(created_at)
ORDER BY date DESC;

-- View: Field Type Distribution
CREATE OR REPLACE VIEW field_type_distribution AS
SELECT 
    field_type,
    input_method,
    COUNT(*) as count
FROM form_fields
GROUP BY field_type, input_method
ORDER BY count DESC;

-- ============================================================
-- Sample Queries for Analytics Dashboard
-- ============================================================

-- Query 1: Get overall stats
-- SELECT * FROM submission_stats;

-- Query 2: Recent submissions
-- SELECT * FROM form_submissions ORDER BY created_at DESC LIMIT 10;

-- Query 3: Voice vs Text usage trend
-- SELECT 
--     DATE(created_at) as date,
--     SUM(CASE WHEN voice_mode_used THEN 1 ELSE 0 END) as voice,
--     SUM(CASE WHEN NOT voice_mode_used THEN 1 ELSE 0 END) as text
-- FROM form_submissions
-- GROUP BY DATE(created_at)
-- ORDER BY date DESC;

-- Query 4: Most common field labels
-- SELECT field_label, COUNT(*) as count 
-- FROM form_fields 
-- GROUP BY field_label 
-- ORDER BY count DESC 
-- LIMIT 20;

-- ============================================================
-- Grant Permissions (adjust principal as needed)
-- ============================================================

-- Grant access to app service principal (replace with your principal)
-- GRANT USE CATALOG ON CATALOG workspace TO `<service-principal>`;
-- GRANT USE SCHEMA ON SCHEMA workspace.pdf_forms TO `<service-principal>`;
-- GRANT SELECT, MODIFY ON TABLE workspace.pdf_forms.form_submissions TO `<service-principal>`;
-- GRANT SELECT, MODIFY ON TABLE workspace.pdf_forms.form_fields TO `<service-principal>`;
-- GRANT SELECT, MODIFY ON TABLE workspace.pdf_forms.audit_log TO `<service-principal>`;
-- GRANT READ VOLUME, WRITE VOLUME ON VOLUME workspace.pdf_forms.uploads TO `<service-principal>`;
-- GRANT READ VOLUME, WRITE VOLUME ON VOLUME workspace.pdf_forms.filled TO `<service-principal>`;

SHOW TABLES;
