import json
from pathlib import Path

import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


def load_json(filename):
    path = DATA_DIR / filename
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError) as exc:
        st.warning(f"Could not read {filename}: {exc}")
        return []


def records(filename):
    data = load_json(filename)
    return data if isinstance(data, list) else []


st.set_page_config(
    page_title="AI Job Outreach Dashboard",
    page_icon="📊",
    layout="wide",
)

st.title("📊 AI Job Outreach Dashboard")
st.caption("Read-only view of your job discovery and outreach pipeline")

# Load existing project data. This dashboard does not write to these files.
jobs = records("shortlisted_jobs.json")
drafts = records("outreach_drafts.json")
approved = records("approved_outreach.json")
sent = records("outreach_sent_log.json")
recruiters = records("recruiter_details_enriched.json")
tracker = records("outreach_tracker.json")
linkedin_queue = records("linkedin_outreach_queue.json")

pending_drafts = [
    item for item in drafts
    if str(item.get("approval_status", "")).lower() == "pending"
]

sent_count = sum(
    1 for item in sent
    if item.get("sent") is True
)

st.subheader("Pipeline overview")

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Shortlisted jobs", len(jobs))
col2.metric("Email drafts", len(drafts))
col3.metric("Pending approval", len(pending_drafts))
col4.metric("Approved outreach", len(approved))
col5.metric("Sent records", sent_count)

st.divider()

overview_tab, jobs_tab, drafts_tab, contacts_tab, tracker_tab = st.tabs(
    ["Overview", "Job Matches", "Email Drafts", "Recruiter Contacts", "Outreach Tracker"]
)

with overview_tab:
    st.subheader("Pipeline status")

    status_data = {
        "Shortlisted jobs": len(jobs),
        "Email drafts": len(drafts),
        "Approved outreach": len(approved),
        "Sent records": sent_count,
        "LinkedIn queue records": len(linkedin_queue),
    }

    st.bar_chart(status_data)

    st.info(
        "Safety: This dashboard is read-only. It does not send emails, "
        "send LinkedIn messages, approve outreach, or modify project data."
    )

with jobs_tab:
    st.subheader("Shortlisted job opportunities")

    if not jobs:
        st.info("No shortlisted jobs found.")
    else:
        for index, job in enumerate(jobs, start=1):
            title = job.get("title", "Untitled job")
            match = job.get("match_percentage", "N/A")

            with st.expander(f"{index}. {title[:110]} — Match: {match}%"):
                st.write("**Match percentage:**", match)
                st.write("**Matched skills:**", ", ".join(map(str, job.get("matched_skills", []))) or "Not available")
                st.write("**Missing skills:**", ", ".join(map(str, job.get("missing_skills", []))) or "Not available")
                st.write("**Job skills:**", ", ".join(map(str, job.get("job_skills", []))) or "Not available")
                st.write("**Published:**", job.get("pubDate", "Not available"))

                link = job.get("link")
                if link:
                    st.markdown(f"[Open job source]({link})")

with drafts_tab:
    st.subheader("Generated email drafts")

    if not drafts:
        st.info("No email drafts found.")
    else:
        for index, draft in enumerate(drafts, start=1):
            title = draft.get("job_title", "Untitled role")
            status = draft.get("approval_status", "Unknown")

            with st.expander(f"{index}. {title[:100]} — {status}"):
                st.write("**Match:**", draft.get("match_percentage", "N/A"))
                validation = draft.get("quality_validation", {})
                if isinstance(validation, dict):
                    st.write("**Validation status:**", validation.get("status", "Not available"))
                    st.write("**Validation issues:**", validation.get("issues", []))

                st.text_area(
                    "Email draft preview",
                    value=draft.get("email_draft", ""),
                    height=260,
                    key=f"draft_{index}",
                    disabled=True,
                )

                link = draft.get("job_link")
                if link:
                    st.markdown(f"[Open job source]({link})")

with contacts_tab:
    st.subheader("Recruiter contact discovery")

    if not recruiters:
        st.info("No recruiter details found.")
    else:
        for index, job in enumerate(recruiters, start=1):
            st.markdown(f"**{index}. {job.get('job_title', 'Untitled role')}**")
            contacts = job.get("potential_contacts", [])

            if not contacts:
                st.caption("No potential contacts found.")
            else:
                for contact in contacts:
                    name = contact.get("name", "Unknown")
                    profile = contact.get("profile_url")
                    st.write(f"- {name}")
                    if profile:
                        st.markdown(f"  [View profile]({profile})")

with tracker_tab:
    st.subheader("Outreach and follow-up tracking")

    if not tracker:
        st.info("No outreach tracking records found.")
    else:
        for index, item in enumerate(tracker, start=1):
            title = item.get("job_title", "Untitled role")

            with st.expander(f"{index}. {title[:100]}"):
                st.write("**Company:**", item.get("company", "Unknown"))
                st.write("**Outreach status:**", item.get("outreach_status", "Not available"))
                st.write("**Reply status:**", item.get("reply_status", "Not available"))
                st.write("**Follow-up status:**", item.get("follow_up_status", "Not available"))
                st.write("**Follow-up date:**", item.get("follow_up_date") or "Not scheduled")
                st.write("**Application status:**", item.get("application_status", "Not available"))

                contacts = item.get("contacts", [])
                if contacts:
                    st.write("**Contacts:**")
                    for contact in contacts:
                        st.write(
                            f"- {contact.get('name', 'Unknown')} "
                            f"({contact.get('channel', 'Unknown channel')}) "
                            f"— {contact.get('email', 'No email')}"
                        )

st.divider()
st.caption("Data is loaded from the project's local data/*.json files.")
