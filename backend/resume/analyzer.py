
import re


ROLE_REQUIREMENTS = {
    "software developer": [
        "data structures",
        "algorithms",
        "oops",
        "sql",
    ],
    "python developer": [
        "python", "sql", "flask", "django", "fastapi",
        "rest api", "git", "oops", "data structures",
    ],
    "java developer": [
        "java", "oops", "spring boot", "sql",
        "hibernate", "rest api", "data structures", "git",
    ],
    "frontend developer": [
        "html", "css", "javascript", "react",
        "typescript", "responsive design", "git", "rest api",
    ],
    "backend developer": [
        "python", "java", "sql", "fastapi", "django",
        "node.js", "rest api", "database", "git",
    ],
    "full stack developer": [
        "html", "css", "javascript", "react", "node.js",
        "python", "sql", "rest api", "git",
    ],
    "ai/ml engineer": [
        "python", "machine learning", "deep learning",
        "artificial intelligence", "pandas", "numpy",
        "scikit-learn", "tensorflow", "pytorch",
    ],
    "data analyst": [
        "python", "sql", "excel", "power bi", "tableau",
        "pandas", "numpy", "data visualization", "statistics",
    ],
    "data scientist": [
        "python", "sql", "machine learning", "statistics",
        "pandas", "numpy", "scikit-learn",
        "data visualization", "deep learning",
    ],
    "cloud engineer": [
        "aws", "azure", "gcp", "linux", "docker",
        "kubernetes", "networking", "python", "git",
    ],
    "devops engineer": [
        "linux", "docker", "kubernetes", "jenkins",
        "ci/cd", "aws", "git", "python", "terraform",
    ],
    "cybersecurity analyst": [
        "networking", "linux", "cybersecurity",
        "penetration testing", "ethical hacking",
        "cryptography", "firewalls", "python",
    ],
}


# At least ONE skill in each group satisfies that requirement.
ALTERNATIVE_SKILL_GROUPS = {
    "software developer": {
        "Programming language": ["python", "java", "c", "c++"],
    },
}


# These skills are useful, but do not reduce the required-skills score.
RECOMMENDED_SKILLS = {
    "software developer": ["git", "problem solving"],
}


PROJECT_IDEAS = {
    "software developer": [
        "Student Management System with CRUD operations and SQL database",
        "Task Management REST API with authentication and role-based access",
        "Online Shopping System with product search, cart and order management",
    ],
    "python developer": [
        "Build a Flask or FastAPI REST API with authentication",
        "Create an automated report generation application",
        "Develop a Python application connected to a SQL database",
    ],
    "java developer": [
        "Build a Java Spring Boot Employee Management System",
        "Create a Library Management System using Java and MySQL",
        "Develop a Spring Boot REST API with authentication",
    ],
    "frontend developer": [
        "Build a responsive e-commerce website using React",
        "Create an interactive dashboard with charts and API integration",
        "Develop a task management interface with responsive design",
    ],
    "backend developer": [
        "Build a REST API with authentication and database integration",
        "Create an order management backend with role-based access",
        "Develop a backend service with validation and automated tests",
    ],
    "full stack developer": [
        "Build a full-stack job portal with login and applications",
        "Create an e-commerce platform with admin and customer dashboards",
        "Develop a task management application with a React frontend and API backend",
    ],
    "ai/ml engineer": [
        "Build a machine learning model for customer churn prediction",
        "Create an image classification application using deep learning",
        "Develop a recommendation system and evaluate its performance",
    ],
    "data analyst": [
        "Create a sales analysis dashboard using SQL and Power BI",
        "Analyze a public dataset and present business insights",
        "Build a customer behavior analysis report",
    ],
    "data scientist": [
        "Build a customer churn prediction model",
        "Create a data science project with feature engineering and model evaluation",
        "Develop a recommendation system using a real dataset",
    ],
    "cloud engineer": [
        "Deploy a web application to AWS, Azure or GCP",
        "Build a cloud storage and backup solution",
        "Create a monitored, scalable cloud application",
    ],
    "devops engineer": [
        "Create a CI/CD pipeline for a web application",
        "Containerize an application using Docker",
        "Deploy an application with automated testing and monitoring",
    ],
    "cybersecurity analyst": [
        "Build a network traffic analysis project",
        "Create a basic vulnerability assessment report for a test environment",
        "Develop a log monitoring and suspicious activity detection tool",
    ],
}


SKILL_ALIASES = {
    "c++": ["cpp"],
    "javascript": ["js"],
    "typescript": ["ts"],
    "node.js": ["nodejs", "node js"],
    "machine learning": ["ml"],
    "artificial intelligence": ["ai"],
    "deep learning": ["dl"],
    "scikit-learn": ["sklearn"],
    "rest api": ["restful api", "rest apis"],
    "power bi": ["powerbi"],
    "ci/cd": ["continuous integration", "continuous deployment"],
    "spring boot": ["springboot"],
    "data structures": ["dsa", "data structure"],
    "algorithms": ["algorithm"],
    "oops": ["object oriented programming", "object-oriented programming"],
}


SECTION_NAMES = {
    "objective": [
        "objective", "career objective", "professional summary",
        "summary", "profile",
    ],
    "skills": [
        "skills", "technical skills", "key skills",
        "technical expertise",
    ],
    "projects": [
        "project", "projects",
        "academic project", "academic projects",
        "personal project", "personal projects",
        "project experience", "project work", "project details",
    ],
    "experience": [
        "experience", "work experience", "internship",
        "internships", "professional experience",
        "certifications", "certificates",
    ],
    "education": [
        "education", "academic qualification",
        "educational qualification", "academic details",
    ],
}


def normalize(text):
    return re.sub(r"\s+", " ", str(text).lower()).strip()


def find_sections(text):
    lines = text.splitlines()
    sections = {key: [] for key in SECTION_NAMES}
    current = None

    heading_lookup = {}

    for section, headings in SECTION_NAMES.items():
        for heading in headings:
            heading_lookup[normalize(heading)] = section

    for line in lines:
        cleaned = normalize(line).strip(" :|-•\t")
        if not cleaned:
            continue

        if cleaned in heading_lookup:
            current = heading_lookup[cleaned]
            continue

        heading_match = re.match(
            r"^([a-z][a-z /&-]{1,45})\s*:$", cleaned
        )

        if heading_match:
            heading = heading_match.group(1).strip()
            if heading in heading_lookup:
                current = heading_lookup[heading]
                continue

        if current:
            sections[current].append(line.strip())

    return {
        key: "\n".join(value)
        for key, value in sections.items()
    }


def contains_term(text, term):
    pattern = (
        r"(?<![a-z0-9])"
        + re.escape(term.lower())
        + r"(?![a-z0-9])"
    )
    return re.search(pattern, text.lower()) is not None


def get_all_skills():
    skills = set()

    for role_skills in ROLE_REQUIREMENTS.values():
        skills.update(role_skills)

    for groups in ALTERNATIVE_SKILL_GROUPS.values():
        for group_skills in groups.values():
            skills.update(group_skills)

    for recommended in RECOMMENDED_SKILLS.values():
        skills.update(recommended)

    skills.update(SKILL_ALIASES.keys())

    return skills


def extract_skills(text):
    normalized_text = normalize(text)
    found = []

    for skill in sorted(get_all_skills()):
        terms = [skill] + SKILL_ALIASES.get(skill, [])

        if any(contains_term(normalized_text, term) for term in terms):
            found.append(skill)

    return sorted(set(found))


def calculate_percentage(matched, required):
    if not required:
        return 0

    return round(
        len(set(matched)) / len(set(required)) * 100
    )


def score_requirements(text, required_skills, alternative_groups):
    """
    Each normal skill is one criterion.
    Each alternative group is one criterion, regardless of
    how many alternatives it contains.
    """
    normalized_text = normalize(text)

    matched = [
        skill for skill in required_skills
        if contains_term(normalized_text, skill)
        or any(
            contains_term(normalized_text, alias)
            for alias in SKILL_ALIASES.get(skill, [])
        )
    ]

    missing = [
        skill for skill in required_skills
        if skill not in matched
    ]

    matched_alternatives = []
    missing_alternative_groups = []

    for group_name, alternatives in alternative_groups.items():
        found_in_group = [
            skill for skill in alternatives
            if contains_term(normalized_text, skill)
            or any(
                contains_term(normalized_text, alias)
                for alias in SKILL_ALIASES.get(skill, [])
            )
        ]

        if found_in_group:
            matched_alternatives.extend(found_in_group)
        else:
            missing_alternative_groups.append(group_name)

    total_criteria = len(required_skills) + len(alternative_groups)
    achieved_criteria = len(matched) + len(matched_alternatives) // 1
    achieved_criteria = len(matched) + sum(
        1 for group_name in alternative_groups
        if group_name not in missing_alternative_groups
    )

    score = (
        round(achieved_criteria / total_criteria * 100)
        if total_criteria else 0
    )

    return {
        "score": score,
        "matched": matched,
        "missing": missing,
        "matched_alternatives": sorted(set(matched_alternatives)),
        "missing_alternative_groups": missing_alternative_groups,
        "total_criteria": total_criteria,
        "achieved_criteria": achieved_criteria,
    }



PROJECT_ROLE_KEYWORDS = {
    "software developer": [
        "python", "java", "c", "c++", "javascript", "html", "css",
        "react", "flask", "django", "fastapi", "node.js",
        "sql", "mysql", "mongodb", "supabase", "api", "database",
        "crud", "authentication", "opencv", "web application",
        "full stack", "machine learning", "generative ai",
    ],
}


def score_project_section(text, role, required_skills):
    normalized_text = normalize(text)

    if not normalized_text:
        return {"score": 0, "matched": [], "matched_alternatives": []}

    keywords = PROJECT_ROLE_KEYWORDS.get(role, required_skills)
    matched = [
        keyword for keyword in keywords
        if contains_term(normalized_text, keyword)
        or any(
            contains_term(normalized_text, alias)
            for alias in SKILL_ALIASES.get(keyword, [])
        )
    ]

    implementation_terms = [
        "developed", "built", "implemented", "designed",
        "created", "integrated", "automated", "deployed",
        "dashboard", "real-time", "management system",
        "tracking", "application", "website",
    ]

    implementation_count = sum(
        1 for term in implementation_terms
        if contains_term(normalized_text, term)
    )

    word_count = len(normalized_text.split())

    score = (
        20
        + min(len(matched), 4) * 10
        + min(implementation_count, 2) * 10
        + round(min(word_count / 60, 1) * 20)
    )

    return {
        "score": min(score, 100),
        "matched": sorted(set(matched)),
        "matched_alternatives": [],
    }



EXPERIENCE_ROLE_KEYWORDS = {
    "software developer": [
        "python", "java", "c", "c++", "javascript",
        "html", "css", "react", "flask", "django",
        "fastapi", "sql", "mysql", "mongodb", "supabase",
        "rest api", "database", "web application",
        "full stack", "git",
    ],
}


def score_experience_section(text, role, required_skills):
    """
    Evaluate practical experience and certification evidence.

    Maximum 100 points:
    - Experience/certification information exists: 20
    - Relevant technologies: 40
    - Responsibilities and actions: 20
    - Specific work details: 20
    """
    normalized_text = normalize(text)

    if not normalized_text:
        return {
            "score": 0,
            "matched": [],
            "matched_alternatives": [],
        }

    keywords = EXPERIENCE_ROLE_KEYWORDS.get(role, required_skills)

    matched = [
        keyword for keyword in keywords
        if contains_term(normalized_text, keyword)
        or any(
            contains_term(normalized_text, alias)
            for alias in SKILL_ALIASES.get(keyword, [])
        )
    ]

    responsibility_terms = [
        "developed", "built", "implemented", "designed",
        "created", "integrated", "managed", "tested",
        "maintained", "deployed", "worked on",
        "responsible for", "hands-on",
    ]

    responsibility_count = sum(
        1 for term in responsibility_terms
        if contains_term(normalized_text, term)
    )

    detail_terms = [
        "application", "website", "project", "system",
        "database", "dashboard", "crud", "api",
        "user interface", "responsive", "automation",
        "task management", "tracking",
    ]

    detail_count = sum(
        1 for term in detail_terms
        if contains_term(normalized_text, term)
    )

    section_points = 20
    technology_points = min(len(matched), 4) * 10
    responsibility_points = min(responsibility_count, 2) * 10
    detail_points = min(detail_count, 2) * 10

    score = min(
        section_points + technology_points
        + responsibility_points + detail_points,
        100,
    )

    return {
        "score": score,
        "matched": sorted(set(matched)),
        "matched_alternatives": [],
    }


def analyze_resume_text(resume_text, target_role, job_description=""):
    if not resume_text or not resume_text.strip():
        raise ValueError("Resume text is empty.")

    if not target_role or not target_role.strip():
        raise ValueError("Please provide a target job role.")

    sections = find_sections(resume_text)
    role = normalize(target_role)

    required_skills = ROLE_REQUIREMENTS.get(role)
    alternative_groups = ALTERNATIVE_SKILL_GROUPS.get(role, {})
    recommended_skills = RECOMMENDED_SKILLS.get(role, [])

    if required_skills is None:
        if job_description.strip():
            required_skills = extract_skills(job_description)
        else:
            required_skills = ROLE_REQUIREMENTS["software developer"]
            alternative_groups = ALTERNATIVE_SKILL_GROUPS["software developer"]
            recommended_skills = RECOMMENDED_SKILLS["software developer"]

    found_skills = extract_skills(resume_text)

    # Overall skill matching
    skills_result = score_requirements(
        resume_text, required_skills, alternative_groups
    )

    matched_skills = (
        skills_result["matched"]
        + skills_result["matched_alternatives"]
    )

    missing_skills = skills_result["missing"]

    # Objective / professional summary: 10%
    objective_result = score_requirements(
        sections["objective"], required_skills, alternative_groups
    )
    objective_score = objective_result["score"]

    # Skills: 30%
    skills_score = skills_result["score"]

    # Projects: 30%
    projects_result = score_project_section(
        sections["projects"], role, required_skills
    )
    projects_score = projects_result["score"]

    # Internship, work experience and certifications: 30%
    experience_result = score_experience_section(
        sections["experience"], role, required_skills
    )
    experience_score = experience_result["score"]

    weights = {
        "objective": 10,
        "skills": 30,
        "projects": 30,
        "experience": 30,
    }

    category_scores = {
        "objective": {
            "score": objective_score,
            "weight": weights["objective"],
            "weighted_score": round(objective_score * 0.10, 2),
        },
        "skills": {
            "score": skills_score,
            "weight": weights["skills"],
            "weighted_score": round(skills_score * 0.30, 2),
        },
        "projects": {
            "score": projects_score,
            "weight": weights["projects"],
            "weighted_score": round(projects_score * 0.30, 2),
        },
        "experience": {
            "score": experience_score,
            "weight": weights["experience"],
            "weighted_score": round(experience_score * 0.30, 2),
        },
    }

    overall_score = round(
        sum(item["weighted_score"] for item in category_scores.values())
    )

    education_text = sections["education"].strip()

    recommended_missing_skills = [
        skill for skill in recommended_skills
        if not contains_term(resume_text, skill)
    ]

    project_matches = (
        projects_result["matched"]
        + projects_result["matched_alternatives"]
    )

    experience_matches = (
        experience_result["matched"]
        + experience_result["matched_alternatives"]
    )

    strengths = []

    if matched_skills:
        strengths.append(
            "Your resume contains relevant skills: "
            + ", ".join(sorted(set(matched_skills)))
        )

    if project_matches:
        strengths.append(
            "Your projects demonstrate relevant technologies: "
            + ", ".join(sorted(set(project_matches)))
        )

    if sections["experience"].strip():
        strengths.append(
            "Your resume includes internship, work experience, "
            "or certification information."
        )

    suggestions = []

    if objective_score < 60:
        suggestions.append(
            "Improve your career objective or professional summary "
            "to highlight your suitability for " + target_role + "."
        )

    if missing_skills:
        suggestions.append(
            "Consider developing these required job-related skills: "
            + ", ".join(missing_skills)
        )

    if skills_result["missing_alternative_groups"]:
        for group_name in skills_result["missing_alternative_groups"]:
            alternatives = alternative_groups[group_name]
            suggestions.append(
                "Add at least one " + group_name.lower()
                + " skill, such as " + ", ".join(alternatives) + "."
            )

    if recommended_missing_skills:
        suggestions.append(
            "Recommended skills to consider learning: "
            + ", ".join(recommended_missing_skills)
        )

    if projects_score < 60:
        suggestions.append(
            "Add detailed projects that demonstrate the technologies "
            "required for this role."
        )

    if experience_score < 60:
        suggestions.append(
            "Highlight relevant internships, practical experience, "
            "and certifications with specific responsibilities."
        )

    if not education_text:
        suggestions.append(
            "Add a clearly labelled Education section to your resume."
        )

    if not suggestions:
        suggestions.append(
            "Keep your resume updated with recent projects, skills, "
            "and professional achievements."
        )

    feedback = (
        f"Your resume has a {overall_score}% match with the "
        f"{target_role} role. "
        f"You matched {skills_result['achieved_criteria']} out of "
        f"{skills_result['total_criteria']} required skill criteria. "
        "Recommended skills are reported separately and do not reduce "
        "your required-skills score."
    )

    projects_section_missing = not sections["projects"].strip()

    project_ideas = (
        PROJECT_IDEAS.get(role, PROJECT_IDEAS["software developer"])
        if projects_section_missing else []
    )

    overall_feedback = (
        f"Your resume has a {overall_score}% match for the {target_role} role. "
        f"Your strongest category is "
        f"{max(category_scores, key=lambda key: category_scores[key]['score'])}. "
        "Improve the lower-scoring categories using the suggestions below. "
        "This is an automated preliminary assessment, not a hiring decision."
    )

    return {
        "score": overall_score,
        "overall_feedback": overall_feedback,
        "projects_section_missing": projects_section_missing,
        "project_ideas": project_ideas,
        "target_role": target_role,
        "category_scores": category_scores,
        "skillsFound": found_skills,
        "skills": found_skills,
        "matched_skills": sorted(set(matched_skills)),
        "missing_skills": missing_skills,
        "matched_alternative_skills": skills_result["matched_alternatives"],
        "missing_alternative_groups": skills_result["missing_alternative_groups"],
        "recommended_skills": recommended_skills,
        "recommended_missing_skills": recommended_missing_skills,
        "required_criteria_count": skills_result["total_criteria"],
        "matched_criteria_count": skills_result["achieved_criteria"],
        "project_matches": sorted(set(project_matches)),
        "experience_matches": sorted(set(experience_matches)),
        "education": education_text or "Education details not found.",
        "strengths": strengths,
        "feedback": feedback,
        "suggestions": suggestions,
        "scoring_method": "Weighted rule-based role matching with alternative skill groups",
        "education_scored": False,
    }