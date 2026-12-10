
import json
from pathlib import Path
from html import escape

INPUT_FILE = "data/job_source_searches.json"
OUTPUT_FILE = "data/recruiter_dashboard.html"


def main():
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        jobs = json.load(file)

    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>AI Job Outreach Agent</title>
        <style>
            body {
                font-family: Arial, sans-serif;
                margin: 30px;
                background: #f4f6f9;
                color: #222;
            }
            h1 { color: #1f2937; }
            .job {
                background: white;
                padding: 20px;
                margin-bottom: 20px;
                border-radius: 10px;
                box-shadow: 0 2px 6px rgba(0,0,0,0.08);
            }
            .query {
                display: inline-block;
                margin: 6px 6px 6px 0;
                padding: 10px 14px;
                background: #2563eb;
                color: white;
                text-decoration: none;
                border-radius: 6px;
            }
            .query:hover { background: #1d4ed8; }
            .score { color: #15803d; font-weight: bold; }
            .job-link { margin-bottom: 12px; }
            .skills {
                color: #555;
                font-size: 14px;
            }
        </style>
    </head>
    <body>
        <h1>AI Job Outreach Agent</h1>
        <p>Shortlisted jobs, skill matches and recruiter/source discovery</p>
    """

    for job in jobs:
        title = escape(job.get("title", "Unknown Job"))
        score = job.get("match_percentage", 0)
        job_link = escape(job.get("link", ""), quote=True)

        matched_skills = job.get("matched_skills", [])
        skills = escape(", ".join(matched_skills))

        html_content += f"""
        <div class="job">
            <h2>{title}</h2>
            <p class="score">Resume Match: {score}%</p>
            <p class="skills">Matched Skills: {skills}</p>
            <p class="job-link">
                <a href="{job_link}" target="_blank">View Original Job Search Result</a>
            </p>
        """

        for search in job.get("source_searches", []):
            query = escape(search.get("query", "Search"))
            url = escape(search.get("url", ""), quote=True)

            html_content += f"""
            <a class="query" href="{url}" target="_blank">
                {query}
            </a>
            """

        html_content += "</div>"

    html_content += """
    </body>
    </html>
    """

    Path("data").mkdir(exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        file.write(html_content)

    print(f"Dashboard generated: {OUTPUT_FILE}")
    print(f"Jobs displayed: {len(jobs)}")


if __name__ == "__main__":
    main()
