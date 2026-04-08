import { useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { useTranslation } from "../../i18n/LanguageContext";

export default function PdfUpload({ onUpload, loading }) {
  const { t } = useTranslation();

  const onDrop = useCallback(
    (files) => {
      if (files.length > 0) onUpload(files[0]);
    },
    [onUpload]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "application/pdf": [".pdf"] },
    maxFiles: 1,
    disabled: loading,
  });

  return (
    <div
      {...getRootProps()}
      className={`upload-zone ${isDragActive ? "active" : ""}`}
    >
      <input {...getInputProps()} />
      {loading ? (
        <>
          <div className="spinner" style={{ width: 24, height: 24, margin: "0 auto 12px" }} />
          <p>{t.upload.uploading}</p>
        </>
      ) : (
        <>
          <div className="upload-icon">&#8593;</div>
          <p>
            {isDragActive
              ? t.upload.dropHere
              : t.upload.dragDrop}
          </p>
          <span className="label mt-4" style={{ opacity: 0.5 }}>
            {t.upload.supports}
          </span>
        </>
      )}
    </div>
  );
}
