import json

from app.outreach.draft_validator import validate_draft

INPUT_FILE = "data/outreach_drafts.json"

with open(INPUT_FILE, "r", encoding="utf-8") as file:
    drafts = json.load(file)

print("=" * 70)
print("OUTREACH DRAFT QUALITY VALIDATION")
print("=" * 70)

passed = 0
failed = 0

for index, draft in enumerate(drafts, start=1):
    result = validate_draft(draft)

    if result["status"] == "passed":
        passed += 1
    else:
        failed += 1

    print(f"\nDraft {index}")
    print(f"Status     : {result['status'].upper()}")
    print(f"Word count : {result['word_count']}")

    if result["issues"]:
        print("Issues:")
        for issue in result["issues"]:
            print(f"  - {issue}")
    else:
        print("No issues detected.")

print("\n" + "=" * 70)
print("VALIDATION SUMMARY")
print("=" * 70)
print(f"Passed : {passed}")
print(f"Failed : {failed}")
print(f"Total  : {len(drafts)}")
