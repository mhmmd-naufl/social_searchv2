import React, { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Pie } from "react-chartjs-2";
import { Chart, ArcElement, Tooltip, Legend } from "chart.js";
import {
  FaUpload,
  FaArrowLeft,
  FaFileCsv,
  FaSpinner,
  FaExclamationCircle,
  FaCheckCircle,
  FaRedo,
} from "react-icons/fa";
import "./Upload.css";

const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/+$/, "");
const MAX_SIZE = 5 * 1024 * 1024;
const CONTOH = "luar biasa mantap, suka sekali!\ntidak suka pelayanannya\nbiasa saja";

Chart.register(ArcElement, Tooltip, Legend);

const SENTIMEN = {
  positif: { label: "Positif", color: "#16a34a" },
  negatif: { label: "Negatif", color: "#dc2626" },
  netral: { label: "Netral", color: "#64748b" },
};

function Upload() {
  const [file, setFile] = useState(null);
  const [pasted, setPasted] = useState("");
  const [sourceName, setSourceName] = useState("");
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const fileInputRef = useRef(null);

  const chooseFile = (selected) => {
    if (!selected) return;
    setFile(selected);
    setPasted("");
    setError(null);
  };

  const handleDrop = (event) => {
    event.preventDefault();
    setDragging(false);
    chooseFile(event.dataTransfer.files?.[0]);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError(null);
    setResult(null);

    let payloadFile = file;
    if (!payloadFile && pasted.trim()) {
      const lines = pasted.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
      payloadFile = new File([JSON.stringify(lines)], "komentar.json", {
        type: "application/json",
      });
    }
    if (!payloadFile) {
      setError("Pilih file CSV/JSON atau tempel komentar terlebih dahulu.");
      return;
    }
    if (payloadFile.size > MAX_SIZE) {
      setError("Ukuran file maksimal 5 MB.");
      return;
    }

    const formData = new FormData();
    formData.append("file", payloadFile);
    if (sourceName.trim()) formData.append("source_name", sourceName.trim());

    setLoading(true);
    try {
      const response = await fetch(`${API_URL}/analyze/upload`, {
        method: "POST",
        body: formData,
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || `HTTP ${response.status}`);
      setResult(body.data);
    } catch (err) {
      setError(err.message || "Gagal menganalisis komentar.");
    } finally {
      setLoading(false);
    }
  };

  const reset = () => {
    setFile(null);
    setPasted("");
    setSourceName("");
    setResult(null);
    setError(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const summary = result?.summary;
  const pieData = summary
    ? {
        labels: ["Positif", "Negatif", "Netral"],
        datasets: [
          {
            data: [summary.positive, summary.negative, summary.neutral],
            backgroundColor: ["#16a34a", "#dc2626", "#64748b"],
            borderWidth: 0,
          },
        ],
      }
    : null;
  const pieOptions = { responsive: true, plugins: { legend: { position: "bottom" } } };

  return (
    <div className="upload-page">
      <header className="upload-header">
        <Link to="/" className="upload-back">
          <FaArrowLeft /> Kembali
        </Link>
        <span className="upload-brand">Social Search</span>
      </header>

      <main className="upload-main">
        <span className="upload-eyebrow">ANALISIS TANPA SCRAPING</span>
        <h1>
          Punya komentar? <span>Analisis langsung.</span>
        </h1>
        <p className="upload-subtitle">
          Unggah CSV/JSON atau tempel komentar dari sumber mana pun. Tidak perlu
          login TikTok, tidak perlu cookie — analisis sentimen berjalan di sini.
        </p>

        <form className="upload-form" onSubmit={handleSubmit}>
          <label
            className={`upload-drop ${dragging ? "dragging" : ""}`}
            onDragOver={(event) => {
              event.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
          >
            <FaFileCsv aria-hidden="true" />
            <span>{file ? file.name : "Tarik file ke sini, atau klik untuk memilih"}</span>
            <small>CSV / JSON · maksimal 5 MB</small>
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,.json,text/csv,application/json"
              onChange={(event) => chooseFile(event.target.files?.[0])}
            />
          </label>

          <details className="upload-example">
            <summary>Lihat contoh format</summary>
            <p>
              <strong>CSV</strong> — cukup satu kolom bernama <code>text</code>,{" "}
              <code>comment</code>, atau <code>komentar</code>:
            </p>
            <pre>{'text,user\n"luar biasa mantap",andin\n"tidak suka",bud'}</pre>
            <p>
              <strong>JSON</strong> — array teks atau array objek:
            </p>
            <pre>{'["luar biasa mantap", "tidak suka"]'}</pre>
            <button type="button" className="upload-example-use" onClick={() => setPasted(CONTOH)}>
              Pakai contoh ini
            </button>
          </details>

          <textarea
            className="upload-paste"
            value={pasted}
            onChange={(event) => {
              setPasted(event.target.value);
              if (event.target.value) setFile(null);
            }}
            placeholder="Atau tempel komentar di sini, satu komentar per baris…"
            rows={5}
          />

          <input
            className="upload-source"
            type="text"
            value={sourceName}
            onChange={(event) => setSourceName(event.target.value)}
            placeholder="Nama sumber (opsional), mis. TikTok / Instagram"
          />

          <div className="upload-actions">
            <button className="upload-submit" type="submit" disabled={loading}>
              {loading ? <FaSpinner className="spin" /> : <FaUpload />}
              {loading ? "Menganalisis…" : "Analisis sentimen"}
            </button>
            {(result || file || pasted) && (
              <button className="upload-reset" type="button" onClick={reset}>
                <FaRedo /> Analisis lagi
              </button>
            )}
          </div>
        </form>

        {error && (
          <div className="upload-error" role="alert">
            <FaExclamationCircle /> {error}
          </div>
        )}

        {result && summary && (
          <section className="upload-result">
            <div className="upload-result-head">
              <h2>
                <FaCheckCircle /> Hasil analisis
              </h2>
              <span className="upload-result-meta">
                {summary.total} komentar • {result.source_name}
              </span>
            </div>

            <div className="upload-grid">
              <div className="upload-chart">
                <Pie data={pieData} options={pieOptions} />
              </div>
              <div className="upload-stats">
                {Object.entries(SENTIMEN).map(([key, meta]) => (
                  <div className="upload-stat" key={key}>
                    <span className="dot" style={{ background: meta.color }} />
                    <span>{meta.label}</span>
                    <strong>
                      {summary[key === "positif" ? "positive" : key === "negatif" ? "negative" : "neutral"]}
                    </strong>
                    <small>{summary.percentages[key]}%</small>
                  </div>
                ))}
              </div>
            </div>

            <div className="upload-comments">
              {result.comments.map((item, index) => (
                <div className="upload-comment" key={`${index}-${item.text}`}>
                  <span
                    className="upload-badge"
                    style={{ background: SENTIMEN[item.sentiment]?.color || "#64748b" }}
                  >
                    {SENTIMEN[item.sentiment]?.label || "Netral"}
                  </span>
                  <span className="upload-comment-text">{item.text}</span>
                </div>
              ))}
            </div>
          </section>
        )}
      </main>
    </div>
  );
}

export default Upload;
