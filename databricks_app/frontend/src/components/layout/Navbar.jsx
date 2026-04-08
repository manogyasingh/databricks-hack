import { NavLink } from "react-router-dom";
import { useEffect, useState } from "react";
import { getConfig } from "../../api";
import { useTranslation } from "../../i18n/LanguageContext";
import StatusBadge from "./StatusBadge";

const UI_LANGUAGES = [
  { code: "en", flag: "EN" },
  { code: "hi", flag: "हि" },
  { code: "mr", flag: "म" },
  { code: "ta", flag: "த" },
];

export default function Navbar() {
  const [cfg, setCfg] = useState(null);
  const { language: uiLang, setLanguage, t } = useTranslation();

  useEffect(() => {
    getConfig().then(setCfg).catch(() => {});
  }, []);

  return (
    <nav className="navbar">
      <div className="flex items-center gap-4">
        <div className="navbar-logo">PF</div>
        <ul className="navbar-links">
          <li>
            <NavLink to="/" className={({ isActive }) => (isActive ? "active" : "")}>
              {t.nav.formFiller}
            </NavLink>
          </li>
          <li>
            <NavLink to="/analytics" className={({ isActive }) => (isActive ? "active" : "")}>
              {t.nav.analytics}
            </NavLink>
          </li>
          <li>
            <NavLink to="/help" className={({ isActive }) => (isActive ? "active" : "")}>
              {t.nav.help}
            </NavLink>
          </li>
        </ul>
      </div>
      <div className="navbar-right">
        <div className="lang-selector">
          {UI_LANGUAGES.map((lang) => (
            <button
              key={lang.code}
              className={`lang-btn ${uiLang === lang.code ? "lang-active" : ""}`}
              onClick={() => setLanguage(lang.code)}
              title={t.langSelector[lang.code]}
            >
              {lang.flag}
            </button>
          ))}
        </div>
        {cfg && (
          <StatusBadge
            status={cfg.openrouter_configured && cfg.sarvam_configured ? "ok" : "warn"}
            label={cfg.openrouter_configured ? t.nav.apiConnected : t.nav.apiMissing}
          />
        )}
      </div>
    </nav>
  );
}
