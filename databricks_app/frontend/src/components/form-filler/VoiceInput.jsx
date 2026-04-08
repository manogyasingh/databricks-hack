import { useState, useRef, useCallback, useEffect } from "react";
import { textToSpeech, speechToText, cleanValue, getTtsPrompt } from "../../api";
import { useTranslation } from "../../i18n/LanguageContext";

const AUTO_ADVANCE_MS = 3000;

export default function VoiceInput({
  field,
  index,
  isActive,
  isLastField,
  language,
  speaker,
  onValueChange,
  onActivate,
  onFieldComplete,
}) {
  const { t } = useTranslation();

  const [recording, setRecording] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [rawTranscript, setRawTranscript] = useState("");
  const [ttsLoading, setTtsLoading] = useState(false);
  const [countdown, setCountdown] = useState(null);
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const countdownRef = useRef(null);
  const prevActiveRef = useRef(isActive);
  const hasAutoPlayedRef = useRef(false);

  const label = field.description || field.label || t.field.fieldLabel(index + 1);

  const cancelCountdown = useCallback(() => {
    if (countdownRef.current) {
      clearInterval(countdownRef.current);
      countdownRef.current = null;
    }
    setCountdown(null);
  }, []);

  const startCountdown = useCallback(() => {
    if (isLastField) return;
    cancelCountdown();

    let remaining = AUTO_ADVANCE_MS / 1000;
    setCountdown(remaining);

    countdownRef.current = setInterval(() => {
      remaining -= 1;
      if (remaining <= 0) {
        cancelCountdown();
        onFieldComplete?.();
      } else {
        setCountdown(remaining);
      }
    }, 1000);
  }, [isLastField, cancelCountdown, onFieldComplete]);

  useEffect(() => {
    return () => cancelCountdown();
  }, [cancelCountdown]);

  // Cancel countdown if this field loses focus
  useEffect(() => {
    if (!isActive) cancelCountdown();
  }, [isActive, cancelCountdown]);

  // Auto-play prompt when this field becomes newly active
  useEffect(() => {
    const becameActive = isActive && !prevActiveRef.current;
    prevActiveRef.current = isActive;

    if (becameActive && !field.value && !hasAutoPlayedRef.current) {
      hasAutoPlayedRef.current = true;
      (async () => {
        setTtsLoading(true);
        try {
          const { prompt } = await getTtsPrompt(label, language);
          const buf = await textToSpeech(prompt, language, speaker);
          const blob = new Blob([buf], { type: "audio/wav" });
          const url = URL.createObjectURL(blob);
          const audio = new Audio(url);
          audio.play();
          audio.onended = () => URL.revokeObjectURL(url);
        } catch (e) {
          console.error("TTS auto-play error:", e);
        } finally {
          setTtsLoading(false);
        }
      })();
    }
  }, [isActive, field.value, label, language, speaker]);

  const playPrompt = useCallback(async () => {
    setTtsLoading(true);
    try {
      const { prompt } = await getTtsPrompt(label, language);
      const buf = await textToSpeech(prompt, language, speaker);
      const blob = new Blob([buf], { type: "audio/wav" });
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audio.play();
      audio.onended = () => URL.revokeObjectURL(url);
    } catch (e) {
      console.error("TTS error:", e);
    } finally {
      setTtsLoading(false);
    }
  }, [label, language, speaker]);

  const startRecording = useCallback(async () => {
    cancelCountdown();
    onActivate();
    chunksRef.current = [];
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream, { mimeType: "audio/webm" });
      mr.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      mr.onstop = async () => {
        stream.getTracks().forEach((tk) => tk.stop());
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        if (blob.size < 1000) return;

        setProcessing(true);
        try {
          const { transcript } = await speechToText(blob, language);
          setRawTranscript(transcript);
          const { cleaned } = await cleanValue(transcript, label);
          onValueChange(cleaned);
          startCountdown();
        } catch (e) {
          console.error("STT error:", e);
        } finally {
          setProcessing(false);
        }
      };
      mediaRecorderRef.current = mr;
      mr.start();
      setRecording(true);
    } catch (e) {
      console.error("Mic access denied:", e);
    }
  }, [language, label, onActivate, onValueChange, cancelCountdown, startCountdown]);

  const stopRecording = useCallback(() => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    }
    setRecording(false);
  }, []);

  return (
    <div
      className={`field-item ${isActive ? "highlighted accent-coral" : ""}`}
      onClick={() => { cancelCountdown(); onActivate(); }}
    >
      <div className="flex items-center justify-between mb-2">
        <label className="input-label" style={{ marginBottom: 0 }}>
          {label}
        </label>
        <span className="label" style={{ opacity: 0.5 }}>
          {field.type}
        </span>
      </div>

      <div className="voice-controls mb-2">
        <button
          className="btn btn-sm"
          onClick={playPrompt}
          disabled={ttsLoading}
        >
          {ttsLoading ? <span className="spinner" /> : t.voice.playPrompt}
        </button>

        <button
          className={`record-btn ${recording ? "recording" : ""}`}
          onClick={recording ? stopRecording : startRecording}
          title={recording ? t.voice.stopRecording : t.voice.startRecording}
        >
          <span className="rec-dot" />
        </button>

        {processing && (
          <span className="flex items-center gap-2">
            <span className="spinner" />
            <span className="label">{t.voice.transcribing}</span>
          </span>
        )}
      </div>

      {rawTranscript && (
        <div className="alert alert-info mb-2" style={{ fontSize: 11 }}>
          {t.voice.raw} <em>{rawTranscript}</em>
        </div>
      )}

      {field.value && (
        <div className="alert alert-success" style={{ fontSize: 12 }}>
          <strong>{field.value}</strong>
        </div>
      )}

      {countdown !== null && (
        <div
          className="flex items-center gap-2 mt-2"
          style={{ fontSize: 12, color: "var(--accent-coral, #e06c5c)" }}
        >
          <span className="spinner" style={{ width: 14, height: 14 }} />
          <span>{t.voice.nextFieldIn(countdown)}</span>
          <button
            className="btn btn-sm"
            style={{ fontSize: 11, padding: "2px 8px" }}
            onClick={(e) => { e.stopPropagation(); cancelCountdown(); }}
          >
            {t.voice.cancelAdvance}
          </button>
        </div>
      )}

      <input
        className="input mt-4"
        type="text"
        value={field.value}
        placeholder={t.voice.orTypeManually}
        onChange={(e) => { cancelCountdown(); onValueChange(e.target.value); }}
      />
    </div>
  );
}
