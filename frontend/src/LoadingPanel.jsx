import React, { useEffect, useState } from "react";
import { FaSpinner, FaClock, FaGamepad, FaCheck, FaTimes, FaArrowRight } from "react-icons/fa";
import "./LoadingPanel.css";

const STAGES = [
  "Menyiapkan browser & cookie…",
  "Mencari video dari kata kunci…",
  "Mengambil komentar satu per satu…",
  "Menganalisis sentimen komentar…",
  "Merangkum hasil untuk Anda…",
];

const QUIZ = [
  { text: "luar biasa mantap, suka sekali!", answer: "positif" },
  { text: "tidak suka sama sekali", answer: "negatif" },
  { text: "biasa saja", answer: "netral" },
  { text: "Bpk Wapres Gibran THEBEST 👍👍", answer: "positif" },
  { text: "jalan rusak parah, kecewa banget", answer: "negatif" },
  { text: "sehat selalu pak 🙏", answer: "positif" },
];

const CHOICES = [
  { value: "positif", label: "Positif" },
  { value: "negatif", label: "Negatif" },
  { value: "netral", label: "Netral" },
];

function LoadingPanel() {
  const [elapsed, setElapsed] = useState(0);
  const [questionIndex, setQuestionIndex] = useState(0);
  const [picked, setPicked] = useState(null);
  const [score, setScore] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => setElapsed((value) => value + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  // Estimasi visual, bukan progres asli dari server (tidak ada endpoint progress).
  const progress = Math.min(92, Math.round((elapsed / 180) * 92));
  const stage = STAGES[Math.min(STAGES.length - 1, Math.floor(elapsed / 40))];
  const minutes = Math.floor(elapsed / 60);
  const seconds = elapsed % 60;
  const timeText = `${minutes}:${String(seconds).padStart(2, "0")}`;

  const question = QUIZ[questionIndex];
  const isCorrect = picked === question.answer;

  const pick = (value) => {
    if (picked) return;
    setPicked(value);
    if (value === question.answer) setScore((value) => value + 1);
  };

  const next = () => {
    setQuestionIndex((index) => (index + 1) % QUIZ.length);
    setPicked(null);
  };

  return (
    <div className="loading-panel">
      <div className="loading-progress">
        <div className="loading-progress-head">
          <span className="loading-spinner">
            <FaSpinner aria-hidden="true" />
          </span>
          <div>
            <h3>{stage}</h3>
            <p>Estimasi total: 2–5 menit, tergantung jumlah video dan komentar.</p>
          </div>
        </div>

        <div
          className="loading-bar"
          role="progressbar"
          aria-valuenow={progress}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label="Perkiraan progres pencarian"
        >
          <span style={{ width: `${progress}%` }} />
        </div>

        <div className="loading-meta">
          <span>
            <FaClock aria-hidden="true" /> Sudah berjalan {timeText}
          </span>
          <span>{progress}% (perkiraan)</span>
        </div>
      </div>

      <div className="minigame">
        <div className="minigame-head">
          <span className="minigame-title">
            <FaGamepad aria-hidden="true" /> Sambil menunggu: tebak sentimennya
          </span>
          <span className="minigame-score">Skor {score}/{QUIZ.length}</span>
        </div>

        <p className="minigame-question">“{question.text}”</p>

        <div className="minigame-choices">
          {CHOICES.map((choice) => (
            <button
              key={choice.value}
              type="button"
              className={[
                "minigame-choice",
                choice.value,
                picked && choice.value === question.answer ? "correct" : "",
                picked && choice.value === picked && !isCorrect ? "wrong" : "",
              ]
                .filter(Boolean)
                .join(" ")}
              onClick={() => pick(choice.value)}
              disabled={Boolean(picked)}
            >
              {choice.label}
            </button>
          ))}
        </div>

        {picked && (
          <div className={`minigame-feedback ${isCorrect ? "ok" : "no"}`}>
            <span>
              {isCorrect ? <FaCheck aria-hidden="true" /> : <FaTimes aria-hidden="true" />}
              {isCorrect
                ? "Tepat! Analisis leksikon juga setuju."
                : `Belum tepat — jawabannya ${question.answer}.`}
            </span>
            <button type="button" onClick={next}>
              Soal berikutnya <FaArrowRight aria-hidden="true" />
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

export default LoadingPanel;
