
import React from "react";

export function AnalysisDashboard({ analysis = {} }) {
  const skills = analysis.skills || [];
  const missingSkills = analysis.missing_skills || [];

  return (
    <section className="analysis-dashboard">
      <h2>Resume Analysis Results</h2>

      <div className="analysis-score">
        <h3>Resume Score</h3>
        <p>
          {analysis.score ?? 0}
          <span>/100</span>
        </p>
      </div>

      <div>
        <h3>Extracted Skills</h3>
        {skills.length > 0 ? (
          <ul>
            {skills.map((skill, index) => (
              <li key={index}>{skill}</li>
            ))}
          </ul>
        ) : (
          <p>No skills found.</p>
        )}
      </div>

      <div>
        <h3>Missing Skills</h3>
        {missingSkills.length > 0 ? (
          <ul>
            {missingSkills.map((skill, index) => (
              <li key={index}>{skill}</li>
            ))}
          </ul>
        ) : (
          <p>No missing skills reported.</p>
        )}
      </div>

      {analysis.feedback && (
        <div>
          <h3>Feedback</h3>
          <p>{analysis.feedback}</p>
        </div>
      )}

      {analysis.suggestions && (
        <div>
          <h3>Suggestions</h3>
          <p>{analysis.suggestions}</p>
        </div>
      )}
    </section>
  );
}
