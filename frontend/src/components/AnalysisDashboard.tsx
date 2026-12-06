import React from "react";

export function AnalysisDashboard({ analysis = {} }) {
  const categories = [
    ["Career Objective", analysis.category_scores?.objective],
    ["Skills", analysis.category_scores?.skills],
    ["Projects", analysis.category_scores?.projects],
    ["Experience & Certifications", analysis.category_scores?.experience],
  ];

  const missingSkills = analysis.missing_skills || [];
  const recommendedSkills = analysis.recommended_missing_skills || [];
  const projectIdeas = analysis.project_ideas || [];
  const suggestions = analysis.suggestions || [];

  return (
    <section className="analysis-dashboard">
      <h2>Resume Analysis Results</h2>

      {/* Overall score */}
      <div className="analysis-score">
        <h3>Overall Resume Match</h3>
        <p>
          {analysis.score ?? 0}
          <span>/100</span>
        </p>
        <p>Target Role: {analysis.target_role}</p>
      </div>

      {/* Category-wise scores */}
      <div className="analysis-section">
        <h3>Category-wise Scores</h3>

        <div className="category-score-grid">
          {categories.map(([name, details]) => (
            <div className="category-score-card" key={name}>
              <h4>{name}</h4>
              <p>{details?.score ?? 0}%</p>
              <small>
                Weight: {details?.weight ?? 0}%
              </small>
            </div>
          ))}
        </div>
      </div>

      {/* Missing required skills */}
      <div className="analysis-section">
        <h3>Missing Required Skills</h3>

        {missingSkills.length > 0 ? (
          <ul>
            {missingSkills.map((skill) => (
              <li key={skill}>{skill}</li>
            ))}
          </ul>
        ) : (
          <p>You have matched all identified required skills.</p>
        )}
      </div>

      {/* Recommended skills */}
      {recommendedSkills.length > 0 && (
        <div className="analysis-section">
          <h3>Recommended Skills to Improve</h3>
          <ul>
            {recommendedSkills.map((skill) => (
              <li key={skill}>{skill}</li>
            ))}
          </ul>
          <small>These are recommendations, not mandatory requirements.</small>
        </div>
      )}

      {/* Project ideas only if project section is missing */}
      {analysis.projects_section_missing && (
        <div className="analysis-section">
          <h3>Project Ideas for {analysis.target_role}</h3>
          <p>Consider adding one of these relevant projects to your resume:</p>
          <ul>
            {projectIdeas.map((idea, index) => (
              <li key={index}>{idea}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Overall feedback */}
      <div className="analysis-section">
        <h3>Overall Feedback</h3>
        <p>{analysis.overall_feedback || analysis.feedback}</p>

        {suggestions.length > 0 && (
          <>
            <h4>Areas to Improve</h4>
            <ul>
              {suggestions.map((suggestion, index) => (
                <li key={index}>{suggestion}</li>
              ))}
            </ul>
          </>
        )}
      </div>

      <p className="scoring-disclaimer">
        This score is an automated preliminary assessment based on
        resume content and job-role requirements. It is not a hiring decision.
      </p>
    </section>
  );
}
