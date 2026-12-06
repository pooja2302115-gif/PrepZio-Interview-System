
import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  Award,
  Bot,
  Building2,
  CheckCircle2,
  Clock,
  FileText,
  LoaderCircle,
  Mic,
  MicOff,
  RotateCcw,
  Volume2,
  BriefcaseBusiness,
  AlertCircle,
} from "lucide-react";
import "./interview.css";

const API_URL = import.meta.env.VITE_API_URL || "/api/v1";

const TECHNICAL_ROLES = [
  "Python Developer",
  "Java Developer",
  "C Developer",
  "C++ Developer",
  "DSA Developer",
  "Full Stack Developer",
];

const GENERAL_ROLES = [
  "Software Developer",
  "Python Developer",
  "Java Developer",
  "Frontend Developer",
  "Backend Developer",
  "Full Stack Developer",
  "AI/ML Engineer",
  "Data Analyst",
  "Data Scientist",
  "Cloud Engineer",
  "DevOps Engineer",
  "Cybersecurity Analyst",
];

const ROLE_SUBJECTS = {
  "Python Developer": ["Python", "DSA"],
  "Java Developer": ["Java", "DSA"],
  "C Developer": ["C", "DSA"],
  "C++ Developer": ["C++", "DSA"],
  "DSA Developer": ["DSA"],
  "Full Stack Developer": [],
};
const DIFFICULTIES = ["Beginner", "Intermediate", "Advanced"];

export default function InterviewPractice({
  session,
  mode = "technical",
  stage = "setup",
}) {
  const navigate = useNavigate();
  const location = useLocation();

  const isTechnical = mode === "technical";
  const title = isTechnical ? "Technical Interview" : "General Interview";
  const jobRoleOptions = isTechnical ? TECHNICAL_ROLES : GENERAL_ROLES;

  const [resume, setResume] = useState(null);
  const [jobRole, setJobRole] = useState("");
  const [subject, setSubject] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [setupError, setSetupError] = useState("");

  const [interviewStarted, setInterviewStarted] = useState(false);
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [error, setError] = useState("");
  const [question, setQuestion] = useState("");
  const [questionNumber, setQuestionNumber] = useState(1);
  const [sessionId, setSessionId] = useState("");
  const [lastFeedback, setLastFeedback] = useState(null);
  const [coverageNotice, setCoverageNotice] = useState("");
  const [transcriptStatus, setTranscriptStatus] = useState("");
  const [recognizedAnswer, setRecognizedAnswer] = useState("");
  const [repeatCounts, setRepeatCounts] = useState({});
  const [results, setResults] = useState(null);

  const recognitionRef = useRef(null);
  const speechRef = useRef(null);
  const sessionData = location.state || {};

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
      if (window.speechSynthesis) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  useEffect(() => {
    if (
      stage === "session" &&
      (!sessionData.jobRole || !sessionData.resume)
    ) {
      navigate(`/interview/${mode}`, { replace: true });
    }
  }, [stage, mode, sessionData.jobRole, sessionData.resume, navigate]);

  function handleResumeChange(event) {
    const file = event.target.files?.[0];

    if (!file) return;

    const allowedTypes = [
      "application/pdf",
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      "text/plain",
    ];

    const extensionAllowed = /\.(pdf|docx|txt)$/i.test(file.name);

    if (!allowedTypes.includes(file.type) && !extensionAllowed) {
      setSetupError("Please upload a PDF, DOCX, or TXT resume.");
      setResume(null);
      return;
    }

    if (file.size > 5 * 1024 * 1024) {
      setSetupError("Resume size must be 5 MB or less.");
      setResume(null);
      return;
    }

    setSetupError("");
    setResume(file);
  }

  function continueToInterview() {
    if (!resume) {
      setSetupError("Please upload your resume.");
      return;
    }

    if (!jobRole) {
      setSetupError("Please select a job role.");
      return;
    }

    if (isTechnical && !ROLE_SUBJECTS[jobRole]?.length) {
      setSetupError(
        "No approved Full-Stack, HTML, CSS, JavaScript, or React Q&A is available yet."
      );
      return;
    }

    if (!isTechnical && !companyName.trim()) {
      setSetupError("Please enter the company name.");
      return;
    }

    navigate(`/interview/${mode}/session`, {
      state: {
        resume,
        jobRole,
        subject,
        difficulty,
        companyName: companyName.trim(),
      },
    });
  }

  async function startInterview() {
    setLoading(true);
    setError("");

    try {
      const formData = new FormData();
      formData.append("mode", mode);
      formData.append("job_role", sessionData.jobRole);
      formData.append("resume", sessionData.resume);
      if (isTechnical && sessionData.subject) {
        formData.append("subject", sessionData.subject);
      }
      if (isTechnical && sessionData.difficulty) {
        formData.append("difficulty", sessionData.difficulty);
      }

      if (!isTechnical) {
        formData.append("company_name", sessionData.companyName || "");
      }

      const response = await fetch(`${API_URL}/interview/start`, {
        method: "POST",
        headers: session?.access_token
          ? { Authorization: `Bearer ${session.access_token}` }
          : {},
        body: formData,
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          data.detail ||
            `Interview service is not available yet (HTTP ${response.status}).`
        );
      }

      const firstQuestion = data.question || data.first_question;

      if (!data.session_id || !firstQuestion) {
        throw new Error("The backend did not return a session ID and first question.");
      }

      setSessionId(data.session_id);
      setQuestion(firstQuestion);
      setCoverageNotice(data.coverage_notice || "");
      setInterviewStarted(true);
      speak(firstQuestion);
    } catch (err) {
      setError(
        err.message ||
          "Unable to start the interview. Please check the backend connection."
      );
    } finally {
      setLoading(false);
    }
  }

  function speak(text) {
    if (!text || !("speechSynthesis" in window)) {
      setError("Text-to-speech is not supported in this browser.");
      return;
    }

    window.speechSynthesis.cancel();

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "en-US";
    utterance.rate = 0.95;

    utterance.onstart = () => setSpeaking(true);
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);

    speechRef.current = utterance;
    window.speechSynthesis.speak(utterance);
  }

  function repeatQuestion() {
    if (!question) return;

    setRepeatCounts((previous) => ({
      ...previous,
      [questionNumber]: (previous[questionNumber] || 0) + 1,
    }));

    speak(question);
  }

  async function submitAnswer(answerText) {
    if (!answerText.trim() || !sessionId) return;

    setListening(false);
    setLoading(true);
    setTranscriptStatus("Your answer was captured. Submitting for evaluation...");
    setError("");

    try {
      const response = await fetch(`${API_URL}/interview/answer`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(session?.access_token
            ? { Authorization: `Bearer ${session.access_token}` }
            : {}),
        },
        body: JSON.stringify({
          session_id: sessionId,
          answer_text: answerText,
        }),
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(data.detail || `Answer evaluation failed (HTTP ${response.status}).`);
      }

      setLastFeedback(data.feedback || data.evaluation || null);
      setTranscriptStatus("Answer evaluated.");

      if (data.is_complete || data.completed) {
        setResults(data.results || data);
        setInterviewStarted(false);
        window.speechSynthesis?.cancel();
        return;
      }

      const nextQuestion = data.next_question || data.question;

      if (!nextQuestion) {
        throw new Error("The backend did not return the next question.");
      }

      setQuestionNumber((previous) => previous + 1);
      setQuestion(nextQuestion);
      speak(nextQuestion);
    } catch (err) {
      setError(err.message || "Unable to submit your answer.");
      setTranscriptStatus("");
    } finally {
      setLoading(false);
    }
  }

  async function endInterview() {
    if (!sessionId) {
      navigate("/");
      return;
    }

    setLoading(true);
    setError("");
    try {
      const response = await fetch(`${API_URL}/interview/end`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(session?.access_token
            ? { Authorization: `Bearer ${session.access_token}` }
            : {}),
        },
        body: JSON.stringify({ session_id: sessionId }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.detail || `Unable to end interview (HTTP ${response.status}).`);
      }

      setResults(data.results || data);
      setInterviewStarted(false);
      window.speechSynthesis?.cancel();
    } catch (err) {
      setError(err.message || "Unable to end the interview.");
    } finally {
      setLoading(false);
    }
  }


  function startListening() {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
      setError(
        "Speech recognition is not supported in this browser. Please use Google Chrome."
      );
      return;
    }

    if (!question || loading || listening) return;

    setError("");
    setRecognizedAnswer("");
    setTranscriptStatus("Listening...");

    const recognition = new SpeechRecognition();
    recognition.lang = "en-US";
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => setListening(true);

    recognition.onresult = (event) => {
      const answer = event.results?.[0]?.[0]?.transcript || "";

      if (answer.trim()) {
        setRecognizedAnswer(answer.trim());
        setTranscriptStatus(
          "Answer captured. Click Submit Answer when you are ready."
        );
      } else {
        setTranscriptStatus("No speech was detected. Please try again.");
      }
    };

    recognition.onerror = (event) => {
      setListening(false);
      setTranscriptStatus("");
      setError(
        event.error === "not-allowed"
          ? "Microphone permission was denied. Allow microphone access in your browser."
          : `Microphone error: ${event.error}`
      );
    };

    recognition.onend = () => setListening(false);

    recognitionRef.current = recognition;
    recognition.start();
  }

  function stopListening() {
    recognitionRef.current?.stop();
    setListening(false);
  }


  if (stage === "setup") {
    return (
      <main className="iv-page">
        <header className="iv-topbar">
          <Link to="/" className="iv-brand">Prep<span>Zio</span></Link>
          <Link to="/" className="iv-back-link">
            <ArrowLeft size={16} /> Dashboard
          </Link>
        </header>

        <section className="iv-setup-wrap">
          <div className="iv-eyebrow">INTERVIEW PREPARATION</div>
          <h1>{title}</h1>
          <p className="iv-subtitle">
            Complete the setup below before starting your AI-powered interview.
          </p>

          <div className="iv-setup-card">
            <div className="iv-step-heading">
              <span className="iv-step-number">01</span>
              <div>
                <h2>Interview details</h2>
                <p>Tell us about the role you are preparing for.</p>
              </div>
            </div>

            <label className="iv-label" htmlFor="iv-resume">Upload your resume</label>
            <label className="iv-upload" htmlFor="iv-resume">
              <FileText size={25} />
              <span>
                <strong>{resume ? resume.name : "Choose your resume"}</strong>
                <small>PDF, DOCX or TXT · Maximum 5 MB</small>
              </span>
              <span className="iv-upload-action">Browse</span>
            </label>
            <input
              id="iv-resume"
              className="iv-hidden-input"
              type="file"
              accept=".pdf,.docx,.txt"
              onChange={handleResumeChange}
            />

            <label className="iv-label" htmlFor="iv-role">Select your job role</label>
            <div className="iv-input-wrap">
              <BriefcaseBusiness size={18} />
              <select
                id="iv-role"
                value={jobRole}
                onChange={(event) => {
                  setJobRole(event.target.value);
                  setSubject("");
                }}
              >
                <option value="">Choose a job role</option>
                {jobRoleOptions.map((role) => (
                  <option key={role} value={role}>{role}</option>
                ))}
              </select>
            </div>

            {isTechnical && jobRole && ROLE_SUBJECTS[jobRole]?.length > 0 && (
              <>
                <label className="iv-label" htmlFor="iv-subject">Subject</label>
                <div className="iv-input-wrap">
                  <select
                    id="iv-subject"
                    value={subject}
                    onChange={(event) => setSubject(event.target.value)}
                  >
                    <option value="">All verified role subjects</option>
                    {ROLE_SUBJECTS[jobRole].map((item) => (
                      <option key={item} value={item}>{item}</option>
                    ))}
                  </select>
                </div>

                <label className="iv-label" htmlFor="iv-difficulty">Difficulty</label>
                <div className="iv-input-wrap">
                  <select
                    id="iv-difficulty"
                    value={difficulty}
                    onChange={(event) => setDifficulty(event.target.value)}
                  >
                    <option value="">Any difficulty</option>
                    {DIFFICULTIES.map((item) => (
                      <option key={item} value={item}>{item}</option>
                    ))}
                  </select>
                </div>
              </>
            )}

            {isTechnical && jobRole && !ROLE_SUBJECTS[jobRole]?.length && (
              <p className="iv-coverage-notice">
                No approved Full-Stack, HTML, CSS, JavaScript, or React Q&amp;A is
                available in the verified dataset. Unverified corpus chunks are
                excluded.
              </p>
            )}

            {!isTechnical && (
              <>
                <label className="iv-label" htmlFor="iv-company">Company name</label>
                <div className="iv-input-wrap">
                  <Building2 size={18} />
                  <input
                    id="iv-company"
                    type="text"
                    placeholder="Enter the company you are applying to"
                    value={companyName}
                    onChange={(event) => setCompanyName(event.target.value)}
                  />
                </div>
              </>
            )}

            {setupError && <p className="iv-error"><AlertCircle size={16} /> {setupError}</p>}

            <button className="iv-primary-btn" onClick={continueToInterview}>
              Continue to Interview <ArrowRight size={18} />
            </button>
          </div>

          <div className="iv-info-row">
            <div><CheckCircle2 size={17} /> Resume-based preparation</div>
            <div><Mic size={17} /> Voice-based answers</div>
            <div><Award size={17} /> AI feedback and scoring</div>
          </div>
        </section>
      </main>
    );
  }

  if (results) {
    const overallScore = results.overall_score ?? results.score ?? 0;
    const questionResults = results.questions || results.question_results || [];

    return (
      <main className="iv-page">
        <header className="iv-topbar">
          <Link to="/" className="iv-brand">Prep<span>Zio</span></Link>
          <Link to="/" className="iv-back-link"><ArrowLeft size={16} /> Dashboard</Link>
        </header>

        <section className="iv-results">
          <div className="iv-eyebrow">INTERVIEW COMPLETED</div>
          <h1>Your interview results</h1>
          <p className="iv-subtitle">Review your performance and identify areas to improve.</p>

          <div className="iv-score-card">
            <Award size={30} />
            <div className="iv-score-number">{overallScore}<small>/100</small></div>
            <strong>Overall Score</strong>
            <p>{results.summary || results.performance_summary || "Your interview evaluation is complete."}</p>
          </div>

          <div className="iv-results-card">
            {coverageNotice && <p className="iv-coverage-notice">{coverageNotice}</p>}
            <h2>Question-wise feedback</h2>
            {questionResults.length ? questionResults.map((item, index) => (
              <div className="iv-question-result" key={item.question_id || index}>
                <div>
                  <strong>Question {index + 1}</strong>
                  <p>{item.question || item.feedback || "Evaluation feedback"}</p>
                  {item.feedback && item.question && <small>{item.feedback}</small>}
                  {item.model_feedback && (
                    <small>Experimental model note: {item.model_feedback}</small>
                  )}
                  {item.correct_points?.length > 0 && (
                    <small>Matched points: {item.correct_points.join("; ")}</small>
                  )}
                  {item.missing_points?.length > 0 && (
                    <small>Missing points: {item.missing_points.join("; ")}</small>
                  )}
                  {item.incorrect_statements?.length > 0 && (
                    <small>Possible contradictions: {item.incorrect_statements.join("; ")}</small>
                  )}
                </div>
                <span>{item.score ?? item.question_score ?? "—"}<small>/10</small></span>
              </div>
            )) : <p className="iv-muted">Detailed question feedback was not returned by the backend.</p>}

            <h3>Strengths</h3>
            <p>{Array.isArray(results.strengths) ? results.strengths.join(", ") : results.strengths || "Not provided."}</p>
            <h3>Areas to improve</h3>
            <p>{Array.isArray(results.weak_areas) ? results.weak_areas.join(", ") : results.weak_areas || "Not provided."}</p>
            <h3>Suggestions</h3>
            <p>{Array.isArray(results.suggestions) ? results.suggestions.join(", ") : results.suggestions || "Not provided."}</p>
          </div>

          <button className="iv-primary-btn" onClick={() => navigate("/")}>
            Back to Dashboard <ArrowRight size={18} />
          </button>
        </section>
      </main>
    );
  }

  return (
    <main className="iv-page iv-session-page">
      <header className="iv-topbar">
        <Link to="/" className="iv-brand">Prep<span>Zio</span></Link>
        <div className="iv-session-mode">{title}</div>
        <button
          type="button"
          className="iv-back-link iv-exit-button"
          onClick={endInterview}
          disabled={loading}
        >
          <ArrowLeft size={16} /> End interview
        </button>
      </header>

      <section className="iv-session-layout">
        <div className="iv-session-heading">
          <div>
            <div className="iv-eyebrow">LIVE INTERVIEW SESSION</div>
            <h1>{title}</h1>
            <p>{sessionData.jobRole}{!isTechnical && sessionData.companyName ? ` · ${sessionData.companyName}` : ""}</p>
          </div>
          <div className="iv-question-count"><Clock size={16} /> Question {questionNumber}</div>
        </div>

        <div className="iv-interview-grid">
          <section className="iv-avatar-panel">
            <div className={`iv-avatar-orb ${speaking ? "is-speaking" : ""}`}>
              <div className="iv-avatar-inner"><Bot size={66} /></div>
            </div>
            <h2>PrepZio AI Interviewer</h2>
            <p>{speaking ? "Speaking..." : listening ? "Listening to your answer..." : loading ? "Evaluating your answer..." : "Your interviewer is ready"}</p>

            {question && (
              <button className="iv-secondary-btn" onClick={repeatQuestion}>
                <RotateCcw size={17} /> Repeat Question
                <span>{repeatCounts[questionNumber] || 0}</span>
              </button>
            )}

            {speaking && <div className="iv-speaking-indicator"><Volume2 size={16} /> Playing question</div>}
          </section>

          <section className="iv-question-panel">
            <div className="iv-panel-label">CURRENT QUESTION</div>
            {coverageNotice && <p className="iv-coverage-notice">{coverageNotice}</p>}

            {!interviewStarted ? (
              <>
                <div className="iv-empty-question">
                  <Bot size={36} />
                  <h2>Ready to begin?</h2>
                  <p>Your resume and selected job role will be used to prepare the interview.</p>
                  <button className="iv-primary-btn" onClick={startInterview} disabled={loading}>
                    {loading ? <><LoaderCircle className="iv-spin" size={18} /> Connecting...</> : <>Start Interview <ArrowRight size={18} /></>}
                  </button>
                </div>
              </>
            ) : (
              <>
                <h2 className="iv-question-text">{question}</h2>

                {lastFeedback && (
                  <div className="iv-feedback-preview">
                    <strong>Previous answer feedback</strong>
                    <p>{typeof lastFeedback === "string" ? lastFeedback : lastFeedback.feedback || lastFeedback.comment || "Your answer was evaluated."}</p>
                    {lastFeedback.model_feedback && (
                      <p><strong>Experimental model note:</strong> {lastFeedback.model_feedback}</p>
                    )}
                    {lastFeedback.score !== undefined && <span>Score: {lastFeedback.score}/10</span>}
                    {lastFeedback.correct_points?.length > 0 && (
                      <p>Matched points: {lastFeedback.correct_points.join("; ")}</p>
                    )}
                    {lastFeedback.missing_points?.length > 0 && (
                      <p>Missing points: {lastFeedback.missing_points.join("; ")}</p>
                    )}
                    {lastFeedback.incorrect_statements?.length > 0 && (
                      <p>Possible contradictions: {lastFeedback.incorrect_statements.join("; ")}</p>
                    )}
                    {lastFeedback.rubric && <small>{lastFeedback.rubric}</small>}
                  </div>
                )}

                <div className="iv-mic-area">
                  <button
                    className={`iv-mic-btn ${listening ? "is-listening" : ""}`}
                    onClick={listening ? stopListening : startListening}
                    disabled={loading}
                    aria-label={listening ? "Stop recording" : "Start recording"}
                  >
                    {listening ? <MicOff size={27} /> : <Mic size={27} />}
                  </button>

                  <strong>
                    {listening
                      ? "Listening to your answer..."
                      : "Click the microphone to answer"}
                  </strong>

                  <p>
                    Your speech will be transcribed automatically. You cannot edit the transcription.
                  </p>

                  {recognizedAnswer && (
                    <div className="iv-feedback-preview">
                      <strong>Recognised answer</strong>
                      <p>{recognizedAnswer}</p>
                    </div>
                  )}

                  <button
                    className="iv-primary-btn"
                    onClick={() => submitAnswer(recognizedAnswer)}
                    disabled={loading || listening || !recognizedAnswer.trim()}
                  >
                    {loading ? (
                      <>
                        <LoaderCircle className="iv-spin" size={18} />
                        Evaluating...
                      </>
                    ) : (
                      <>
                        Submit Answer <ArrowRight size={18} />
                      </>
                    )}
                  </button>
                </div>

                
              </>
            )}

            {transcriptStatus && <p className="iv-status-message">{transcriptStatus}</p>}
            {loading && <p className="iv-status-message"><LoaderCircle className="iv-spin" size={16} /> Processing your answer...</p>}
            {error && <p className="iv-error"><AlertCircle size={16} /> {error}</p>}
          </section>
        </div>

        <div className="iv-session-footer">
          <span><CheckCircle2 size={16} /> Resume: {sessionData.resume?.name}</span>
          <span>Microphone access is required for voice answers.</span>
        </div>
      </section>
    </main>
  );
}
