
import React, { useState } from "react";

export function UploadSection({ onAnalyze, loading = false }) {
  const [file, setFile] = useState(null);
  const [jobRole, setJobRole] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();

    if (!file || !jobRole.trim()) {
      alert("Please select a resume and enter a job role.");
      return;
    }

    onAnalyze?.(file, jobRole);
  };

  return (
    <section className="upload-section">
      <h2>Upload Your Resume</h2>
      <p>Upload your resume to analyze your skills and job-role match.</p>

      <form onSubmit={handleSubmit}>
        <label htmlFor="resume-file">Choose Resume</label>
        <input
          id="resume-file"
          type="file"
          accept=".pdf,.doc,.docx,.txt"
          onChange={(e) => setFile(e.target.files?.[0] || null)}
        />

        {file && <p>Selected: {file.name}</p>}

        <label htmlFor="job-role">Select or enter job role</label>
        <input
          id="job-role"
          type="text"
          placeholder="Example: Python Developer"
          value={jobRole}
          onChange={(e) => setJobRole(e.target.value)}
        />

        <button type="submit" disabled={loading}>
          {loading ? "Analyzing..." : "Analyze Resume"}
        </button>
      </form>
    </section>
  );
}
