import { useEffect, useState, useCallback } from "react";
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import MetricCard from "./MetricCard";
import {
  getAnalyticsStats,
  getLanguageBreakdown,
  getDailySubmissions,
  getRecentSubmissions,
} from "../../api";
import { useTranslation } from "../../i18n/LanguageContext";

export default function Analytics() {
  const { t } = useTranslation();

  const [stats, setStats] = useState(null);
  const [languages, setLanguages] = useState([]);
  const [daily, setDaily] = useState([]);
  const [recent, setRecent] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [s, l, d, r] = await Promise.all([
        getAnalyticsStats(),
        getLanguageBreakdown(),
        getDailySubmissions(),
        getRecentSubmissions(),
      ]);
      setStats(s.data?.[0] || null);
      setLanguages(l.data || []);
      setDaily(d.data || []);
      setRecent(r.data || []);
    } catch {
      // Delta tables may not exist yet
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="container">
      <section className="hero">
        <h1>{t.analytics.title}</h1>
        <div className="hero-sub">
          {t.analytics.subtitle}
        </div>
      </section>

      <hr className="divider" />

      <div className="flex items-center justify-between mb-6">
        <h3>{t.analytics.overview}</h3>
        <button className="btn btn-sm" onClick={load} disabled={loading}>
          {loading ? <span className="spinner" /> : t.analytics.refresh}
        </button>
      </div>

      {/* Metrics */}
      <div className="bento bento-4 mb-6">
        <MetricCard
          label={t.analytics.totalSubmissions}
          value={stats?.total_submissions ?? 0}
          accent="accent-forest"
        />
        <MetricCard
          label={t.analytics.voiceSubmissions}
          value={stats?.voice_submissions ?? 0}
          accent="accent-coral"
        />
        <MetricCard
          label={t.analytics.fieldsFilled}
          value={stats?.total_fields_filled ?? 0}
          accent="accent-mint"
        />
        <MetricCard
          label={t.analytics.avgTime}
          value={
            stats?.avg_processing_time != null
              ? `${Number(stats.avg_processing_time).toFixed(1)}s`
              : "N/A"
          }
          accent="accent-gold"
        />
      </div>

      {/* Charts */}
      <div className="split mb-6">
        <div className="card">
          <h3 className="mb-4" style={{ fontSize: 16 }}>{t.analytics.submissionsByLanguage}</h3>
          {languages.length > 0 ? (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={languages}>
                <CartesianGrid stroke="rgba(58,58,56,0.1)" />
                <XAxis dataKey="language_used" tick={{ fontSize: 10, fontFamily: "JetBrains Mono" }} />
                <YAxis tick={{ fontSize: 10, fontFamily: "JetBrains Mono" }} />
                <Tooltip
                  contentStyle={{
                    background: "#F7F7F5",
                    border: "1px solid rgba(58,58,56,0.2)",
                    borderRadius: 2,
                    fontFamily: "JetBrains Mono",
                    fontSize: 11,
                  }}
                />
                <Bar dataKey="count" fill="#1A3C2B" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="label" style={{ opacity: 0.5, padding: 32, textAlign: "center" }}>
              {t.analytics.noLanguageData}
            </p>
          )}
        </div>

        <div className="card">
          <h3 className="mb-4" style={{ fontSize: 16 }}>{t.analytics.dailySubmissions}</h3>
          {daily.length > 0 ? (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={daily}>
                <CartesianGrid stroke="rgba(58,58,56,0.1)" />
                <XAxis dataKey="date" tick={{ fontSize: 10, fontFamily: "JetBrains Mono" }} />
                <YAxis tick={{ fontSize: 10, fontFamily: "JetBrains Mono" }} />
                <Tooltip
                  contentStyle={{
                    background: "#F7F7F5",
                    border: "1px solid rgba(58,58,56,0.2)",
                    borderRadius: 2,
                    fontFamily: "JetBrains Mono",
                    fontSize: 11,
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="submissions"
                  stroke="#FF8C69"
                  strokeWidth={2}
                  dot={{ fill: "#FF8C69", r: 3 }}
                />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <p className="label" style={{ opacity: 0.5, padding: 32, textAlign: "center" }}>
              {t.analytics.noDailyData}
            </p>
          )}
        </div>
      </div>

      {/* Recent submissions table */}
      <div className="card">
        <h3 className="mb-4" style={{ fontSize: 16 }}>{t.analytics.recentSubmissions}</h3>
        {recent.length > 0 ? (
          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>{t.analytics.tableId}</th>
                  <th>{t.analytics.tableUser}</th>
                  <th>{t.analytics.tablePages}</th>
                  <th>{t.analytics.tableFields}</th>
                  <th>{t.analytics.tableVoice}</th>
                  <th>{t.analytics.tableLanguage}</th>
                  <th>{t.analytics.tableTime}</th>
                  <th>{t.analytics.tableDate}</th>
                </tr>
              </thead>
              <tbody>
                {recent.map((row, i) => (
                  <tr key={i}>
                    <td>{row.submission_id}</td>
                    <td>{row.user_id}</td>
                    <td>{row.num_pages}</td>
                    <td>{row.num_fields}</td>
                    <td>{row.voice_mode_used ? t.analytics.yes : t.analytics.no}</td>
                    <td>{row.language_used}</td>
                    <td>{Number(row.processing_time_seconds).toFixed(1)}s</td>
                    <td>{row.created_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="label" style={{ opacity: 0.5, padding: 32, textAlign: "center" }}>
            {t.analytics.noSubmissions}
          </p>
        )}
      </div>

      <div style={{ height: 64 }} />
    </div>
  );
}
