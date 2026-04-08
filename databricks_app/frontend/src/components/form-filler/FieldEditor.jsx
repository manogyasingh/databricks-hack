import { useTranslation } from "../../i18n/LanguageContext";

export default function FieldEditor({ field, index, fieldNumber, isActive, onValueChange, onFocus }) {
  const { t } = useTranslation();

  return (
    <div
      className={`field-item ${isActive ? "highlighted accent-forest" : ""}`}
      onClick={onFocus}
    >
      <label className="input-label">
        <span className="field-badge" data-active={isActive || undefined}>
          {fieldNumber}
        </span>
        {field.description || field.label || t.field.fieldLabel(index + 1)}
        <span style={{ float: "right", opacity: 0.5 }}>{field.type}</span>
      </label>
      <input
        className="input"
        type="text"
        value={field.value}
        placeholder={field.description || field.label ? t.field.enterPlaceholder(field.description || field.label) : t.field.enterValue}
        onChange={(e) => onValueChange(e.target.value)}
        onFocus={onFocus}
      />
    </div>
  );
}
