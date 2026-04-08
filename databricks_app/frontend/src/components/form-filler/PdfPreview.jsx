import { useTranslation } from "../../i18n/LanguageContext";

export default function PdfPreview({ imageBase64, fields, activeFieldIdx, onFieldClick }) {
  const { t } = useTranslation();

  return (
    <div className="pdf-preview-wrap">
      <img
        src={`data:image/png;base64,${imageBase64}`}
        alt={t.preview.pdfPage}
        draggable={false}
      />

      {fields.map((f, i) => {
        const [x1, y1, x2, y2] = f.box_2d;
        const isActive = i === activeFieldIdx;

        return (
          <div
            key={i}
            className={`bbox-overlay ${isActive ? "bbox-active" : ""}`}
            style={{
              left: `${x1 / 10}%`,
              top: `${y1 / 10}%`,
              width: `${(x2 - x1) / 10}%`,
              height: `${(y2 - y1) / 10}%`,
            }}
            onClick={() => onFieldClick?.(i)}
          >
            <span className={`bbox-badge ${isActive ? "bbox-badge-active" : ""}`}>
              {i + 1}
            </span>
            {f.value && (
              <span className="bbox-text">{f.value}</span>
            )}
          </div>
        );
      })}
    </div>
  );
}
