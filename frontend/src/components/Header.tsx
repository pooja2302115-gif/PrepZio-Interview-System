
import React from "react";

export function Header({ title = "Resume Analyzer", subtitle = "Analyze your resume and discover your career opportunities." }) {
  return (
    <header className="resume-header">
      <div>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
    </header>
  );
}
