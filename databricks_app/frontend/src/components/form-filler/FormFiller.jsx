import { useState, useCallback } from "react";
import PdfUpload from "./PdfUpload";
import PdfPreview from "./PdfPreview";
import FieldEditor from "./FieldEditor";
import VoiceInput from "./VoiceInput";
import CornerMarkers from "../ui/CornerMarkers";
import { uploadPdf, analyzePdf, generatePdf } from "../../api";
import { useTranslation } from "../../i18n/LanguageContext";

export default function FormFiller() {
  const { t } = useTranslation();

  const [submissionId, setSubmissionId] = useState(null);
  const [pages, setPages] = useState([]);
  const [fields, setFields] = useState([]);
  const [activePage, setActivePage] = useState(0);
  const [activeFieldIdx, setActiveFieldIdx] = useState(null);
  const [voiceMode, setVoiceMode] = useState(false);
  const [language, setLanguage] = useState("en-IN");
  const [speaker, setSpeaker] = useState("anushka");

  const [uploading, setUploading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState(null);
  const [done, setDone] = useState(false);

  const handleUpload = useCallback(async (file) => {
    setError(null);
    setUploading(true);
    try {
      const data = await uploadPdf(file);
      setSubmissionId(data.submission_id);
      setPages(data.pages);
      setFields([]);
      setDone(false);
    } catch (e) {
      setError(e.message);
    } finally {
      setUploading(false);
    }
  }, []);

  const handleAnalyze = useCallback(async () => {
    if (!submissionId) return;
    setError(null);
    setAnalyzing(true);
    try {
      const data = await analyzePdf(submissionId);
      const fieldsWithValues = (data.fields || []).map((f) => ({
        ...f,
        value: "",
      }));
      setFields(fieldsWithValues);
      setActiveFieldIdx(fieldsWithValues.length > 0 ? 0 : null);
    } catch (e) {
      setError(e.message);
    } finally {
      setAnalyzing(false);
    }
  }, [submissionId]);

  const updateFieldValue = useCallback((idx, value) => {
    setFields((prev) => prev.map((f, i) => (i === idx ? { ...f, value } : f)));
  }, []);

  const advanceToNextField = useCallback((currentIdx) => {
    setActiveFieldIdx((prev) => {
      if (prev !== currentIdx) return prev;
      const next = currentIdx + 1;
      if (next < fields.length) {
        const nextPage = fields[next].page;
        if (nextPage !== activePage) setActivePage(nextPage);
        return next;
      }
      return prev;
    });
  }, [fields, activePage]);

  const handleGenerate = useCallback(async () => {
    if (!submissionId) return;
    setError(null);
    setGenerating(true);
    try {
      const blob = await generatePdf(submissionId, fields, voiceMode, language);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "filled_form.pdf";
      a.click();
      URL.revokeObjectURL(url);
      setDone(true);
    } catch (e) {
      setError(e.message);
    } finally {
      setGenerating(false);
    }
  }, [submissionId, fields, voiceMode, language]);

  const handleReset = useCallback(() => {
    setSubmissionId(null);
    setPages([]);
    setFields([]);
    setActivePage(0);
    setActiveFieldIdx(null);
    setDone(false);
    setError(null);
  }, []);

  const pageFields = fields.filter((f) => f.page === activePage);
  const pageCount = pages.length;

  return (
    <div className="container">
      {/* Hero */}
      <section className="hero">
        <h1>{t.form.title}</h1>
        <div className="hero-sub">
          {t.form.subtitle}
        </div>
      </section>

      <hr className="divider" />

      {/* Upload / Analyze */}
      {!submissionId && (
        <section className="section" style={{ borderBottom: "none" }}>
          <CornerMarkers className="card" style={{ maxWidth: 640, margin: "0 auto" }}>
            <PdfUpload onUpload={handleUpload} loading={uploading} />
            <span className="corner-bl" />
            <span className="corner-br" />
          </CornerMarkers>
        </section>
      )}

      {error && (
        <div className="alert alert-error mb-4">{error}</div>
      )}

      {submissionId && fields.length === 0 && !analyzing && (
        <section className="section" style={{ borderBottom: "none", textAlign: "center" }}>
          <p className="label mb-4">
            {t.form.pagesUploaded(pageCount)}
          </p>
          <button className="btn btn-primary btn-lg" onClick={handleAnalyze}>
            {t.form.analyzePdf}
          </button>
        </section>
      )}

      {analyzing && (
        <section className="section" style={{ borderBottom: "none", textAlign: "center" }}>
          <div className="spinner" style={{ width: 24, height: 24 }} />
          <p className="label mt-4">{t.form.analyzingPages}</p>
        </section>
      )}

      {/* Editor */}
      {fields.length > 0 && (
        <>
          <section className="section" style={{ borderBottom: "none" }}>
            {/* Controls row */}
            <div className="flex items-center justify-between mb-6" style={{ flexWrap: "wrap", gap: 12 }}>
              <h3>{t.form.fillDetails}</h3>
              <div className="flex items-center gap-4">
                <label className="label" style={{ marginBottom: 0 }}>{t.form.voiceMode}</label>
                <label className="toggle">
                  <input
                    type="checkbox"
                    checked={voiceMode}
                    onChange={(e) => setVoiceMode(e.target.checked)}
                  />
                  <span className="toggle-track" />
                  <span className="toggle-thumb" />
                </label>

                {voiceMode && (
                  <>
                    <select
                      className="input"
                      style={{ width: "auto" }}
                      value={language}
                      onChange={(e) => setLanguage(e.target.value)}
                    >
                      <option value="en-IN">English (India)</option>
                      <option value="hi-IN">Hindi</option>
                      <option value="ta-IN">Tamil</option>
                      <option value="te-IN">Telugu</option>
                      <option value="kn-IN">Kannada</option>
                      <option value="ml-IN">Malayalam</option>
                      <option value="mr-IN">Marathi</option>
                      <option value="bn-IN">Bengali</option>
                      <option value="gu-IN">Gujarati</option>
                      <option value="pa-IN">Punjabi</option>
                    </select>
                    <select
                      className="input"
                      style={{ width: "auto" }}
                      value={speaker}
                      onChange={(e) => setSpeaker(e.target.value)}
                    >
                      {["anushka","manisha","vidya","arya","priya","neha","kavya","abhilash","karun","hitesh","rahul","amit","dev"].map((v) => (
                        <option key={v} value={v}>{v}</option>
                      ))}
                    </select>
                  </>
                )}
              </div>
            </div>

            {/* Page tabs */}
            {pageCount > 1 && (
              <div className="flex gap-2 mb-6">
                {pages.map((p) => (
                  <button
                    key={p.index}
                    className={`btn btn-sm ${p.index === activePage ? "btn-primary" : ""}`}
                    onClick={() => { setActivePage(p.index); setActiveFieldIdx(fields.findIndex((f) => f.page === p.index)); }}
                  >
                    {t.form.page} {p.index + 1}
                  </button>
                ))}
              </div>
            )}

            {/* Split: fields + preview */}
            <div className="split">
              <div className="field-list">
                {pageFields.map((field, i) => {
                  const globalIdx = fields.indexOf(field);
                  return voiceMode ? (
                    <VoiceInput
                      key={globalIdx}
                      field={field}
                      index={globalIdx}
                      isActive={globalIdx === activeFieldIdx}
                      isLastField={globalIdx === fields.length - 1}
                      language={language}
                      speaker={speaker}
                      onValueChange={(val) => updateFieldValue(globalIdx, val)}
                      onActivate={() => setActiveFieldIdx(globalIdx)}
                      onFieldComplete={() => advanceToNextField(globalIdx)}
                    />
                  ) : (
                    <FieldEditor
                      key={globalIdx}
                      field={field}
                      index={globalIdx}
                      fieldNumber={i + 1}
                      isActive={globalIdx === activeFieldIdx}
                      onValueChange={(val) => updateFieldValue(globalIdx, val)}
                      onFocus={() => setActiveFieldIdx(globalIdx)}
                    />
                  );
                })}
              </div>

              <div>
                {pages[activePage] && (
                  <PdfPreview
                    imageBase64={pages[activePage].image}
                    fields={pageFields}
                    activeFieldIdx={activeFieldIdx !== null ? pageFields.indexOf(fields[activeFieldIdx]) : null}
                    onFieldClick={(localIdx) => {
                      const globalIdx = fields.indexOf(pageFields[localIdx]);
                      if (globalIdx !== -1) setActiveFieldIdx(globalIdx);
                    }}
                  />
                )}
              </div>
            </div>
          </section>

          <hr className="divider" />

          {/* Generate */}
          <section style={{ padding: "32px 0 64px", textAlign: "center" }}>
            {done ? (
              <div className="alert alert-success" style={{ display: "inline-block" }}>
                {t.form.pdfSuccess}
                <button className="btn btn-sm" style={{ marginLeft: 16 }} onClick={handleReset}>
                  {t.form.startOver}
                </button>
              </div>
            ) : (
              <button
                className="btn btn-primary btn-lg"
                onClick={handleGenerate}
                disabled={generating}
              >
                {generating && <span className="spinner" />}
                {t.form.generatePdf}
              </button>
            )}
          </section>
        </>
      )}
    </div>
  );
}
