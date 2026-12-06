import './resume.css';
import { useEffect, useState } from 'react';
import { Header } from './components/Header';
import { UploadSection } from './components/UploadSection';
import { AnalysisDashboard } from './components/AnalysisDashboard';
import { AnalysisLoading } from './components/AnalysisLoading';

const API_URL = import.meta.env.VITE_API_URL || '/api/v1';

async function analyzeResume(payload) {
  const formData = new FormData();
  if (payload.file) {
    formData.append('file', payload.file);
  } else {
    formData.append('resume_text', payload.resumeText || '');
  }
  formData.append('target_role', payload.targetRole);
  formData.append('job_description', payload.jobDescription || '');

  let response;
  try {
    response = await fetch(`${API_URL}/resume/analyze`, {
      method: 'POST',
      body: formData,
    });
  } catch {
    throw new Error('Cannot reach the analysis service. Start FastAPI on port 8000 and try again.');
  }

  const responseText = await response.text();
  let result;
  try {
    result = responseText ? JSON.parse(responseText) : null;
  } catch {
    throw new Error(`The analysis service returned an invalid response (HTTP ${response.status}).`);
  }
  if (!response.ok) {
    const detail = result?.detail;
    throw new Error(typeof detail === 'string' ? detail : `Resume analysis failed (HTTP ${response.status}).`);
  }
  if (!result?.analysis || !Array.isArray(result.analysis.skillsFound)) {
    throw new Error('The analysis service returned an incomplete report. Restart FastAPI and try again.');
  }
  return result.analysis;
}

export default function ResumeChecker() {
  const [analysis, setAnalysis] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    document.title = 'Prepzio - Resume Checker';
  }, []);

  const handleAnalyze = async (payload) => {
    setIsLoading(true);
    setError('');

    try {
      const report = await analyzeResume(payload);
      setAnalysis(report);
    } catch (err) {
      setError(err.message || 'Resume analysis failed.');
    } finally {
      setIsLoading(false);
    }
  };

  const resetAnalysis = () => {
    setAnalysis(null);
    setIsLoading(false);
  };

  return (
    <div className="resume-page">
      <Header onReset={resetAnalysis} hasResult={Boolean(analysis)} />
      <main className="resume-main">
        {!analysis && !isLoading && <UploadSection onAnalyze={handleAnalyze} isLoading={isLoading} />}
        {isLoading && <AnalysisLoading />}
        {analysis && <AnalysisDashboard analysis={analysis} onReset={resetAnalysis} />}
        {error && (
          <div style={{
            padding: '15px',
            marginBottom: '20px',
            color: '#dc2626',
            background: 'rgba(220, 38, 38, 0.08)',
            borderRadius: '10px'
          }}>
            {error}
          </div>
        )}
      </main>
    </div>
  );
}
