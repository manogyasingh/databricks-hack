import { useTranslation } from "../../i18n/LanguageContext";

export default function Help() {
  const { t } = useTranslation();

  return (
    <div className="container">
      <section className="hero">
        <h1>{t.help.title}</h1>
        <div className="hero-sub">
          {t.help.subtitle}
        </div>
      </section>

      <hr className="divider" />

      <div style={{ maxWidth: 720 }}>
        {/* About */}
        <Section num="01" title={t.help.aboutTitle}>
          <p>
            <strong>{t.help.aboutDescription}</strong>
          </p>
          <ol>
            {t.help.aboutFeatures.map((feat, i) => (
              <li key={i}>{feat}</li>
            ))}
          </ol>
        </Section>

        <Section num="02" title={t.help.indianAiTitle}>
          <p>{t.help.indianAiDesc}</p>
          <div className="bento bento-2x2 mt-4">
            <LangItem code="hi-IN" name="Hindi" />
            <LangItem code="en-IN" name="English (India)" />
            <LangItem code="ta-IN" name="Tamil" />
            <LangItem code="te-IN" name="Telugu" />
            <LangItem code="kn-IN" name="Kannada" />
            <LangItem code="ml-IN" name="Malayalam" />
            <LangItem code="mr-IN" name="Marathi" />
            <LangItem code="bn-IN" name="Bengali" />
            <LangItem code="gu-IN" name="Gujarati" />
            <LangItem code="pa-IN" name="Punjabi" />
          </div>
        </Section>

        <Section num="03" title={t.help.apiKeysTitle}>
          <p>{t.help.apiKeysDesc}</p>
          <CodeBlock>{`OPENROUTER_API_KEY  — Vision LLM (form field detection)
SARVAM_API_KEY     — Indian language TTS/STT
SQL_WAREHOUSE_ID   — Delta Lake operations`}</CodeBlock>
        </Section>

        <Section num="04" title={t.help.unityCatalogTitle}>
          <p>{t.help.unityCatalogDesc}</p>
          <CodeBlock>{`-- Create schema (using 'workspace' catalog on Free Edition)
CREATE SCHEMA IF NOT EXISTS workspace.pdf_forms;

-- Create volumes for PDF storage
CREATE VOLUME IF NOT EXISTS workspace.pdf_forms.uploads;
CREATE VOLUME IF NOT EXISTS workspace.pdf_forms.filled;

-- Create Delta tables (see setup/create_tables.sql)`}</CodeBlock>
        </Section>

        <Section num="05" title={t.help.troubleshootingTitle}>
          <Faq q={t.help.faqApiKey}>
            {t.help.faqApiKeyAnswer}
          </Faq>
          <Faq q={t.help.faqVolume}>
            {t.help.faqVolumeAnswer} <code>workspace.pdf_forms</code>.
          </Faq>
          <Faq q={t.help.faqAnalytics}>
            {t.help.faqAnalyticsAnswer}
          </Faq>
        </Section>
      </div>

      <div style={{ height: 64 }} />
    </div>
  );
}

function Section({ num, title, children }) {
  return (
    <section className="section">
      <div className="flex items-center gap-4 mb-4">
        <span className="label text-coral">{num}</span>
        <h3>{title}</h3>
      </div>
      <div style={{ paddingLeft: 36 }}>{children}</div>
    </section>
  );
}

function LangItem({ code, name }) {
  return (
    <div style={{ padding: 12 }}>
      <span className="label">{code}</span>
      <span style={{ marginLeft: 8 }}>{name}</span>
    </div>
  );
}

function CodeBlock({ children }) {
  return (
    <pre
      className="mt-4"
      style={{
        fontFamily: "var(--font-mono)",
        fontSize: 12,
        lineHeight: 1.6,
        background: "#fff",
        border: "var(--hairline)",
        borderRadius: 2,
        padding: 16,
        overflowX: "auto",
        whiteSpace: "pre",
      }}
    >
      {children}
    </pre>
  );
}

function Faq({ q, children }) {
  return (
    <div className="field-item mb-4">
      <div className="label mb-2" style={{ color: "var(--coral)" }}>
        {q}
      </div>
      <p style={{ fontSize: 13 }}>{children}</p>
    </div>
  );
}
