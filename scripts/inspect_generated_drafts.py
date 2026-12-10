import json

with open("data/outreach_drafts.json", "r", encoding="utf-8") as file:
    drafts = json.load(file)

print(f"Total drafts: {len(drafts)}")

for index, draft in enumerate(drafts, start=1):
    email = draft.get("email_draft", "")

    print(f"\n{'=' * 60}")
    print(f"DRAFT {index}")
    print(f"{'=' * 60}")
    print(f"Validation: {draft.get('quality_validation', {}).get('status')}")
    print(f"Approval status: {draft.get('approval_status')}")
    print(f"Akshay present: {'Akshay' in email}")
    print(f"Placeholder present: {'[' in email and ']' in email}")
    print(email)